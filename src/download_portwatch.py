"""
Download IMF PortWatch chokepoint data (SPEC.md §1.1).

What this script does
---------------------
1. Downloads the list of chokepoints (ID, name, coordinates, ...).
2. Downloads the daily table of ship transits and estimated cargo tonnes
   for every chokepoint, page by page.
3. Keeps every raw server answer in  data/raw/portwatch/  (cached: a file that
   already exists is never downloaded again), and writes two clean tables:
     data/processed/chokepoints_daily.csv   one row per (chokepoint, day)
     data/processed/chokepoints.csv         one row per chokepoint

Why "pages"?
------------
The ArcGIS server answers at most `page_size` rows per request. With N rows
in total we must ask ceil(N / page_size) times:
    rows 0 .. 999, then rows 1000 .. 1999, then 2000 .. 2999, ...
The request parameter `resultOffset` says where a page starts. The server
sets `exceededTransferLimit = true` while more rows remain after the page.

Data citation: "Sources: UN Global Platform; IMF PortWatch (portwatch.imf.org)."

Run from the project folder:   python src/download_portwatch.py
"""

import json
from pathlib import Path

import pandas as pd
import requests
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def load_config() -> dict:
    """Read all project parameters from config.yaml."""
    with open(PROJECT_ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_json(url: str, params: dict, http: dict) -> dict:
    """
    Ask a web server for JSON and return it as a Python dict.

    ArcGIS reports some errors with HTTP status 200 and an "error" key in
    the JSON, so we check for both kinds of failure. On any failure we stop
    with the exact error (SPEC rule 2: never invent data).
    """
    headers = {"User-Agent": http["user_agent"]}
    response = requests.get(url, params=params, headers=headers,
                            timeout=http["timeout_seconds"])
    response.raise_for_status()
    data = response.json()
    if isinstance(data, dict) and "error" in data:
        raise RuntimeError(f"Server error from {response.url}: {data['error']}")
    return data


def cached_json(path: Path, url: str, params: dict, http: dict) -> dict:
    """
    Return the JSON saved in `path`; download and save it first if missing.

    This is the cache (SPEC rule 6): a second run reads from disk and makes
    no web requests, so results are reproducible from data/raw/.
    """
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = fetch_json(url, params, http)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def layer_url(query_url: str) -> str:
    """Turn '.../FeatureServer/0/query' into the layer address '.../FeatureServer/0'."""
    return query_url.rsplit("/query", 1)[0]


# ---------------------------------------------------------------------------
# Downloading
# ---------------------------------------------------------------------------
def download_layer_metadata(name: str, query_url: str, raw_dir: Path, http: dict) -> dict:
    """Save the layer description (field names, types, record limits)."""
    path = raw_dir / f"{name}_layer.json"
    return cached_json(path, layer_url(query_url), {"f": "json"}, http)


def download_record_count(name: str, query_url: str, raw_dir: Path, http: dict) -> int:
    """Ask the server how many rows the table has (used to check the paging)."""
    path = raw_dir / f"{name}_count.json"
    params = {"where": "1=1", "returnCountOnly": "true", "f": "json"}
    return cached_json(path, query_url, params, http)["count"]


def page_params(offset: int, page_size: int, order_by: str) -> dict:
    """Query parameters for one page: rows offset .. offset + page_size - 1."""
    return {
        "where": "1=1",             # no filter: all rows
        "outFields": "*",           # all columns
        "f": "json",
        "resultOffset": offset,      # first row of this page
        "resultRecordCount": page_size,
        "orderByFields": order_by,   # fixed order so pages never overlap
    }


def download_all_pages(name: str, query_url: str, raw_dir: Path,
                       page_size: int, order_by: str, http: dict) -> list:
    """
    Download every page of a table and return all rows (as dicts).

    Page number p covers rows  p * page_size  to  (p + 1) * page_size - 1.
    We stop when the server says no rows remain after this page.
    """
    rows = []
    offset = 0
    while True:
        path = raw_dir / f"{name}_page_{offset:06d}.json"
        page = cached_json(path, query_url, page_params(offset, page_size, order_by), http)
        features = page.get("features", [])
        rows.extend(feature["attributes"] for feature in features)
        if not page.get("exceededTransferLimit", False) or not features:
            break
        offset += page_size
    return rows


def volume_params(year: int, iso3: str) -> dict:
    """
    Ask the SERVER to add up one year of daily port data, per port
    (a "statistics" query), instead of downloading every daily row:
        import_t(port) = sum over the days of the year of `import`   [tonnes]
        export_t(port) = sum over the days of the year of `export`   [tonnes]
        days(port)     = number of daily rows that were added up
    """
    stats = [{"statisticType": "sum", "onStatisticField": field,
              "outStatisticFieldName": f"{field}_t"} for field in ("import", "export")]
    stats.append({"statisticType": "count", "onStatisticField": "ObjectId",
                  "outStatisticFieldName": "days"})
    return {"where": f"year={year} AND ISO3='{iso3}'", "outStatistics": json.dumps(stats),
            "groupByFieldsForStatistics": "portid,portname,ISO3", "f": "json"}


def download_port_volumes(countries: list, year: int, url: str, raw_dir: Path,
                          http: dict) -> pd.DataFrame:
    """Yearly import and export tonnes of every port of the given countries."""
    rows = []
    for iso3 in countries:
        path = raw_dir / f"port_volumes_{year}_{iso3}.json"
        answer = cached_json(path, url, volume_params(year, iso3), http)
        if answer.get("exceededTransferLimit"):
            raise RuntimeError(f"{iso3}: too many ports for one statistics answer")
        rows.extend(feature["attributes"] for feature in answer["features"])
    table = pd.DataFrame(rows).rename(columns={"ISO3": "iso3"})
    table["year"] = year
    return (table[["iso3", "portid", "portname", "year", "import_t", "export_t", "days"]]
            .sort_values(["iso3", "portid"]).reset_index(drop=True))


# ---------------------------------------------------------------------------
# Cleaning
# ---------------------------------------------------------------------------
def check_row_count(rows: list, expected: int, name: str) -> None:
    """Stop if the pages do not add up to the count the server reported."""
    if len(rows) != expected:
        raise RuntimeError(
            f"{name}: downloaded {len(rows)} rows but the server reported {expected}. "
            "The raw cache may mix two data versions; delete data/raw/portwatch/ and rerun."
        )


def clean_daily(rows: list) -> pd.DataFrame:
    """
    Make the daily table tidy: real dates, no server ID column, sorted.

    Each row is one chokepoint on one day (UTC). Columns n_* count ships;
    columns capacity_* are estimated cargo in metric tons (PortWatch estimate
    of each ship's payload = utilisation x deadweight tonnage, summed).
    """
    daily = pd.DataFrame(rows).drop(columns=["ObjectId"])
    daily["date"] = pd.to_datetime(daily["date"], format="%Y-%m-%d")
    daily = daily.sort_values(["portid", "date"]).reset_index(drop=True)
    duplicates = daily.duplicated(subset=["portid", "date"]).sum()
    if duplicates:
        raise RuntimeError(f"daily data: {duplicates} duplicated (portid, date) rows")
    return daily


def check_snapshot_date(daily: pd.DataFrame, data_as_of: str) -> None:
    """
    Stop if the cached data does not end on the snapshot date in config.yaml.

    The project uses one frozen PortWatch snapshot ("data as of" date), so
    every result can be reproduced from the same raw files.
    """
    last_day = str(daily["date"].max().date())
    if last_day != data_as_of:
        raise RuntimeError(f"PortWatch data ends {last_day}, but config.yaml says "
                           f"portwatch.data_as_of = {data_as_of}")


def clean_chokepoints(rows: list) -> pd.DataFrame:
    """Chokepoint list sorted by its number (chokepoint1, chokepoint2, ...)."""
    points = pd.DataFrame(rows).drop(columns=["ObjectId"])
    points["number"] = points["portid"].str.extract(r"(\d+)$", expand=False).astype(int)
    return points.sort_values("number").drop(columns=["number"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Checkpoint report
# ---------------------------------------------------------------------------
def print_checkpoint(daily: pd.DataFrame, points: pd.DataFrame,
                     daily_fields: list, point_fields: list) -> None:
    """Print the PortWatch part of Checkpoint 1 (SPEC.md §3)."""
    print("=" * 70)
    print("CHECKPOINT 1 - IMF PortWatch")
    print("=" * 70)
    print(f"Daily rows: {len(daily):,}")
    print(f"Date range: {daily['date'].min().date()} -> {daily['date'].max().date()}")
    print(f"Chokepoints in daily data: {daily['portid'].nunique()}")
    days = daily.groupby("portid")["date"].agg(["min", "max", "count"])
    table = points[["portid", "portname", "lat", "lon"]].merge(
        days, left_on="portid", right_index=True, how="left")
    print(f"\nChokepoints ({len(points)}):")
    print(table.to_string(index=False))
    print(f"\nFields, chokepoint list ({len(point_fields)}): {', '.join(point_fields)}")
    print(f"\nFields, daily table ({len(daily_fields)}): {', '.join(daily_fields)}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    config = load_config()
    pw, http = config["portwatch"], config["http"]
    raw_dir = PROJECT_ROOT / config["paths"]["raw_dir"] / "portwatch"
    processed_dir = PROJECT_ROOT / config["paths"]["processed_dir"]
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    tables = {"chokepoints": pw["chokepoints_query_url"], "daily": pw["daily_query_url"],
              "ports": pw["ports_query_url"]}
    rows, fields = {}, {}
    for name, url in tables.items():
        meta = download_layer_metadata(name, url, raw_dir, http)
        fields[name] = [f["name"] for f in meta["fields"]]
        expected = download_record_count(name, url, raw_dir, http)
        rows[name] = download_all_pages(name, url, raw_dir, pw["page_size"],
                                        pw["order_by_field"], http)
        check_row_count(rows[name], expected, name)

    daily = clean_daily(rows["daily"])
    check_snapshot_date(daily, pw["data_as_of"])
    points = clean_chokepoints(rows["chokepoints"])
    daily.to_csv(processed_dir / "chokepoints_daily.csv", index=False, date_format="%Y-%m-%d")
    points.to_csv(processed_dir / "chokepoints.csv", index=False)

    # Ports: locations (all ports) and yearly volumes (countries split over coasts)
    ports = pd.DataFrame(rows["ports"]).drop(columns=["ObjectId"]).sort_values(["ISO3", "portid"])
    ports.to_csv(processed_dir / "ports.csv", index=False)
    volumes = download_port_volumes(list(config["country_splits"]), pw["port_volume_year"],
                                    pw["daily_ports_query_url"], raw_dir, http)
    volumes.to_csv(processed_dir / "port_volumes.csv", index=False)

    print_checkpoint(daily, points, fields["daily"], fields["chokepoints"])
    print(f"\nPorts database: {len(ports):,} ports; fields: {', '.join(fields['ports'])}")
    print(f"Port volumes {pw['port_volume_year']} (split countries): {len(volumes)} ports, "
          f"days per port {volumes['days'].min()}-{volumes['days'].max()}")
    print((volumes.groupby("iso3")[["import_t", "export_t"]].sum() / 1e6).round(1)
          .rename(columns=lambda c: c.replace("_t", " (Mt)")).to_string())


if __name__ == "__main__":
    main()
