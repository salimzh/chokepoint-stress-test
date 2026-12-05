"""
Download GDP by country from the World Bank API (SPEC.md §1.3).

We need GDP to express each country's cost of a chokepoint closure as a
share of its economy (Phase 4.6:  cost share = delta_cost / GDP).

What this script does
---------------------
1. Downloads the World Bank country list. It also contains aggregates
   ("World", "Euro area", "High income", ...). Aggregates have region id "NA";
   we drop them so that only real economies remain.
2. Downloads indicator NY.GDP.MKTP.CD (GDP, current US$) for all years.
3. For EACH country keeps its latest available value (human decision at
   Checkpoint 1, option b). Not every country has published the newest year,
   so the year can differ between countries; it is stored in `gdp_year`.
   A value older than `stale_before_year` is flagged  stale = True.
4. Adds economies the World Bank does not cover (Taiwan) from the IMF World
   Economic Outlook (config.yaml -> gdp.imf_weo).
5. Writes data/processed/gdp.csv with columns
       iso3, country, gdp_year, gdp_usd, stale, source
Raw answers are cached in data/raw/gdp/ (SPEC rule 6).

Run from the project folder:   python src/download_gdp.py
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


def fetch_json(url: str, params: dict, http: dict):
    """
    Download JSON from the World Bank API.

    A good answer is a list [page_info, rows]. An error answer is a list with
    one element holding a "message"; we stop and show it (SPEC rule 2).
    """
    headers = {"User-Agent": http["user_agent"]}
    response = requests.get(url, params=params, headers=headers,
                            timeout=http["timeout_seconds"])
    response.raise_for_status()
    data = response.json()
    if not (isinstance(data, list) and len(data) == 2):
        raise RuntimeError(f"Unexpected World Bank answer from {response.url}: {data}")
    return data


def cached_pages(name: str, url: str, params: dict, raw_dir: Path, http: dict) -> list:
    """
    Download every page of a World Bank API query and return all rows.

    Each page is saved as  <name>_page<N>.json ; saved pages are reused.
    """
    rows, page, pages = [], 1, 1
    while page <= pages:
        path = raw_dir / f"{name}_page{page}.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            data = fetch_json(url, {**params, "page": page}, http)
            path.write_text(json.dumps(data), encoding="utf-8")
        pages = data[0]["pages"]
        rows.extend(data[1] or [])
        page += 1
    return rows


# ---------------------------------------------------------------------------
# Building the GDP table
# ---------------------------------------------------------------------------
def real_countries(rows: list) -> pd.DataFrame:
    """Keep economies, drop aggregates (World Bank marks aggregates with region id 'NA')."""
    table = pd.DataFrame({
        "iso3": [r["id"] for r in rows],
        "country": [r["name"] for r in rows],
        "region_id": [r["region"]["id"] for r in rows],
    })
    return table[table["region_id"] != "NA"].drop(columns="region_id")


def gdp_long(rows: list) -> pd.DataFrame:
    """One row per (country, year) with a known GDP value."""
    table = pd.DataFrame({
        "iso3": [r["countryiso3code"] for r in rows],
        "gdp_year": [int(r["date"]) for r in rows],
        "gdp_usd": [r["value"] for r in rows],
    })
    return table.dropna(subset=["gdp_usd"])


def latest_value_per_country(all_years: pd.DataFrame) -> pd.DataFrame:
    """
    For each country keep only the row with the highest gdp_year.

    Example: if a country has values for 2022, 2023 and 2024 (but not 2025),
    we keep its 2024 value.
    """
    newest_first = all_years.sort_values(["iso3", "gdp_year"], ascending=[True, False])
    return newest_first.drop_duplicates(subset="iso3", keep="first")


def imf_weo_rows(weo: dict, raw_dir: Path, http: dict) -> pd.DataFrame:
    """
    GDP from the IMF World Economic Outlook for economies missing from the
    World Bank. The IMF gives billions of US$, so  gdp_usd = value x 10^9.
    The answer is cached in data/raw/gdp/ like every other download.
    """
    rows = []
    for code, info in weo["countries"].items():
        path = raw_dir / f"imf_weo_{weo['indicator']}_{info['imf']}.json"
        if not path.exists():
            # No custom User-Agent here: the IMF server answers 403 to ours
            # (tested 2026-12-05) and accepts the requests library's default.
            response = requests.get(weo["url"].format(code=info["imf"]),
                                    timeout=http["timeout_seconds"])
            response.raise_for_status()
            path.write_text(response.text, encoding="utf-8")
        series = json.loads(path.read_text(encoding="utf-8"))["values"][weo["indicator"]][info["imf"]]
        rows.append({"iso3": code, "country": info["name"], "gdp_year": weo["year"],
                     "gdp_usd": series[str(weo["year"])] * 1e9,
                     "source": f"IMF {weo['edition']} ({weo['indicator']}, code {info['imf']})"})
    return pd.DataFrame(rows)


def add_stale_flag(gdp: pd.DataFrame, stale_before_year: int) -> pd.DataFrame:
    """stale = True when the value is older than `stale_before_year`."""
    return gdp.assign(stale=gdp["gdp_year"] < stale_before_year)


# ---------------------------------------------------------------------------
# Checkpoint report
# ---------------------------------------------------------------------------
def print_checkpoint(result: pd.DataFrame, countries: pd.DataFrame,
                     stale_before_year: int) -> None:
    """Print the GDP part of Checkpoint 1: coverage, years used, stale values."""
    print("=" * 70)
    print("CHECKPOINT 1 - World Bank GDP (NY.GDP.MKTP.CD, current US$)")
    print("=" * 70)
    print(f"Economies in World Bank list (aggregates removed): {len(countries)}")
    print(f"Countries with a GDP value: {len(result)}")
    for row in result[~result["source"].str.startswith("World Bank")].itertuples():
        print(f"  from {row.source}: {row.iso3} {row.country} {row.gdp_year}: "
              f"{row.gdp_usd / 1e9:,.1f} billion USD")
    print(f"Latest year overall: {result['gdp_year'].max()}")
    print(f"Countries by gdp_year: {result['gdp_year'].value_counts().sort_index().to_dict()}")
    stale = result[result["stale"]]
    print(f"Stale (gdp_year < {stale_before_year}): {len(stale)}: "
          + ", ".join(f"{r.iso3} {r.country} ({r.gdp_year})" for r in stale.itertuples()))
    no_value = sorted(set(countries["iso3"]) - set(result["iso3"]))
    names = countries.set_index("iso3")["country"]
    print(f"No GDP value in any year ({len(no_value)}): "
          + ", ".join(f"{c} {names[c]}" for c in no_value))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    config = load_config()
    gdp_cfg, http = config["gdp"], config["http"]
    raw_dir = PROJECT_ROOT / config["paths"]["raw_dir"] / "gdp"
    processed_dir = PROJECT_ROOT / config["paths"]["processed_dir"]
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    base = {"format": "json", "per_page": gdp_cfg["per_page"]}
    country_rows = cached_pages("countries", gdp_cfg["countries_url"], base, raw_dir, http)
    window = f"{gdp_cfg['first_year']}:{gdp_cfg['last_year']}"
    indicator_url = gdp_cfg["indicator_url"].format(indicator=gdp_cfg["indicator"])
    name = f"{gdp_cfg['indicator']}_{window.replace(':', '-')}"
    gdp_rows = cached_pages(name, indicator_url, {**base, "date": window}, raw_dir, http)

    countries = real_countries(country_rows)
    all_years = gdp_long(gdp_rows).merge(countries, on="iso3")  # inner join drops aggregates
    latest = latest_value_per_country(all_years).assign(
        source=f"World Bank WDI ({gdp_cfg['indicator']})")
    latest = pd.concat([latest, imf_weo_rows(gdp_cfg["imf_weo"], raw_dir, http)])
    result = (add_stale_flag(latest, gdp_cfg["stale_before_year"])
              [["iso3", "country", "gdp_year", "gdp_usd", "stale", "source"]]
              .sort_values("iso3").reset_index(drop=True))
    result.to_csv(processed_dir / "gdp.csv", index=False)

    print_checkpoint(result, countries, gdp_cfg["stale_before_year"])


if __name__ == "__main__":
    main()
