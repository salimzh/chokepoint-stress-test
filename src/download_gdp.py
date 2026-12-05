"""
Download GDP by country from the World Bank API (SPEC.md §1.3).

We need GDP to express each country's cost of a chokepoint closure as a
share of its economy (Phase 4.6:  cost share = delta_cost / GDP).

What this script does
---------------------
1. Downloads the World Bank country list. It also contains aggregates
   ("World", "Euro area", "High income", ...). Aggregates have region id "NA";
   we drop them so that only real economies remain.
2. Downloads indicator NY.GDP.MKTP.CD (GDP, current US$) for a window of
   years, and picks the LATEST YEAR that has data.
3. Writes data/processed/gdp.csv with columns  iso3, country, year, gdp_usd.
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
        "year": [int(r["date"]) for r in rows],
        "gdp_usd": [r["value"] for r in rows],
    })
    return table.dropna(subset=["gdp_usd"])


def latest_year(gdp: pd.DataFrame) -> int:
    """The latest year for which at least one country has a GDP value."""
    return int(gdp["year"].max())


# ---------------------------------------------------------------------------
# Checkpoint report
# ---------------------------------------------------------------------------
def print_checkpoint(result: pd.DataFrame, all_years: pd.DataFrame,
                     countries: pd.DataFrame, year: int) -> None:
    """Print the GDP part of Checkpoint 1, plus coverage of earlier years."""
    print("=" * 70)
    print("CHECKPOINT 1 - World Bank GDP (NY.GDP.MKTP.CD, current US$)")
    print("=" * 70)
    print(f"Economies in World Bank list (aggregates removed): {len(countries)}")
    print(f"Latest year with data: {year}")
    print(f"Countries with GDP in {year}: {len(result)}")
    print(f"Sum of their GDP: {result['gdp_usd'].sum() / 1e12:,.2f} trillion USD")
    per_year = all_years.groupby("year")["iso3"].nunique()
    print(f"Countries with data by year: {per_year.to_dict()}")
    previous = set(all_years.loc[all_years["year"] == year - 1, "iso3"])
    dropped = sorted(previous - set(result["iso3"]))
    names = countries.set_index("iso3")["country"]
    print(f"Have {year - 1} GDP but no {year} GDP ({len(dropped)}): "
          + ", ".join(f"{c} ({names[c]})" for c in dropped))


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
    year = latest_year(all_years)
    result = (all_years[all_years["year"] == year]
              [["iso3", "country", "year", "gdp_usd"]]
              .sort_values("iso3").reset_index(drop=True))
    result.to_csv(processed_dir / "gdp.csv", index=False)

    print_checkpoint(result, all_years, countries, year)


if __name__ == "__main__":
    main()
