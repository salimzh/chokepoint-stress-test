"""
Download CEPII BACI bilateral trade data (SPEC.md §1.2).

What BACI is
------------
BACI lists, for one year, every trade flow  exporter i -> importer j  of
product k (6-digit Harmonized System code). Columns:
    t = year, i = exporter code, j = importer code, k = HS6 product,
    v = value in THOUSAND US dollars, q = quantity in METRIC TONS.
Some rows have no quantity (q missing); SPEC Phase 3 will impute those.

What this script does
---------------------
1. Downloads the BACI zip of the release in config.yaml into data/raw/baci/
   (skipped if the file is already there: SPEC rule 6).
2. Finds the most recent year's CSV and the country-codes CSV inside the zip
   (we read them straight from the zip; nothing is changed on disk).
3. Prints the BACI part of Checkpoint 1: year, rows, world totals, and the
   share of rows with missing q.

If the download fails, the script stops and tells you how to download the
zip by hand (SPEC.md §1.2).

Run from the project folder:   python src/download_baci.py
"""

import re
import zipfile
from pathlib import Path

import pandas as pd
import requests
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHUNK_BYTES = 1024 * 1024  # read the download 1 MB at a time


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def load_config() -> dict:
    """Read all project parameters from config.yaml."""
    with open(PROJECT_ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def baci_url(baci: dict) -> str:
    """Fill the URL template, e.g. .../BACI_HS22_V202601.zip."""
    return baci["url_template"].format(hs_version=baci["hs_version"], release=baci["release"])


# ---------------------------------------------------------------------------
# Downloading
# ---------------------------------------------------------------------------
def download_file(url: str, target: Path, http: dict) -> None:
    """
    Stream a large file to disk, then check its size.

    We write to 'name.part' and rename only at the end, so an interrupted
    download is never mistaken for a complete file by the cache check.
    """
    part = target.with_name(target.name + ".part")
    headers = {"User-Agent": http["user_agent"]}
    with requests.get(url, stream=True, headers=headers, timeout=http["timeout_seconds"]) as r:
        r.raise_for_status()
        expected = int(r.headers.get("Content-Length", 0))
        written = 0
        with open(part, "wb") as f:
            for chunk in r.iter_content(chunk_size=CHUNK_BYTES):
                f.write(chunk)
                written += len(chunk)
                if written % (50 * CHUNK_BYTES) < CHUNK_BYTES:
                    print(f"  ... {written / 1e6:,.0f} MB of {expected / 1e6:,.0f} MB")
    if expected and written != expected:
        raise RuntimeError(f"Incomplete download: got {written} bytes, expected {expected}")
    part.rename(target)


def get_baci_zip(baci: dict, raw_dir: Path, http: dict) -> Path:
    """Return the path of the BACI zip, downloading it only if missing."""
    url = baci_url(baci)
    target = raw_dir / url.rsplit("/", 1)[1]
    if target.exists():
        print(f"BACI zip already cached: {target}")
        return target
    print(f"Downloading {url}")
    try:
        download_file(url, target, http)
    except Exception as error:
        raise SystemExit(
            f"\nBACI download FAILED: {error!r}\n"
            f"Please download {url}\n"
            f"by hand and save it as {target}, then rerun this script."
        )
    return target


# ---------------------------------------------------------------------------
# Finding files inside the zip
# ---------------------------------------------------------------------------
def years_in_zip(names: list, baci: dict) -> dict:
    """Map year -> file name for files like BACI_HS22_Y2024_V202601.csv."""
    pattern = re.compile(rf"BACI_{baci['hs_version']}_Y(\d{{4}})_{baci['release']}\.csv$")
    found = {}
    for name in names:
        match = pattern.search(name)
        if match:
            found[int(match.group(1))] = name
    return found


def year_file(names: list, baci: dict) -> str:
    """
    Return the CSV of the configured year, and check it is the newest one.

    SPEC.md §1.2 asks for only the most recent full year.
    """
    years = years_in_zip(names, baci)
    year = baci["year"]
    if year not in years:
        raise RuntimeError(f"Year {year} not in zip; years found: {sorted(years)}")
    if year != max(years):
        raise RuntimeError(f"config year {year} is not the newest year in the zip "
                           f"({max(years)}); update baci.year in config.yaml")
    return years[year]


def country_codes_file(names: list) -> str:
    """Return the name of the country-codes CSV inside the zip."""
    matches = [n for n in names if re.search(r"country_codes_V\d+\.csv$", n)]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one country-codes file in the zip, found {matches}")
    return matches[0]


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------
def read_trade(zip_path: Path, member: str) -> pd.DataFrame:
    """
    Read one BACI year file from the zip.

    The product code k is kept as text so leading zeros survive ("010121").
    A missing quantity is an empty field ("2024,4,31,902710,0.032,"),
    which pandas reads as NaN (= missing).
    """
    dtypes = {"t": "int16", "i": "int32", "j": "int32", "k": "string",
              "v": "float64", "q": "float64"}
    with zipfile.ZipFile(zip_path) as z, z.open(member) as f:
        return pd.read_csv(f, dtype=dtypes)


def read_country_codes(zip_path: Path, member: str) -> pd.DataFrame:
    """
    Read the BACI country-codes table (numeric code -> ISO3 and name).

    keep_default_na=False stops pandas from turning the text "NA" into a
    missing value (it is a real code: Namibia's ISO2 code is NA).
    """
    with zipfile.ZipFile(zip_path) as z, z.open(member) as f:
        return pd.read_csv(f, keep_default_na=False, na_values=[""])


# ---------------------------------------------------------------------------
# Checkpoint report
# ---------------------------------------------------------------------------
def print_checkpoint(trade: pd.DataFrame, codes: pd.DataFrame, zip_names: list,
                     year_member: str, codes_member: str) -> None:
    """
    Print the BACI part of Checkpoint 1.

    World value in USD = sum(v) x 1000, because v is in thousand USD.
    World tonnes = sum(q) over rows where q is known (missing q is skipped).
    """
    missing_q = trade["q"].isna()
    print("=" * 70)
    print("CHECKPOINT 1 - CEPII BACI")
    print("=" * 70)
    print(f"Files in zip: {', '.join(zip_names)}")
    print(f"Year file used: {year_member}")
    print(f"Year(s) in file: {sorted(trade['t'].unique().tolist())}")
    print(f"Rows: {len(trade):,}")
    print(f"Exporters: {trade['i'].nunique()}, importers: {trade['j'].nunique()}, "
          f"HS6 products: {trade['k'].nunique():,}")
    print(f"World total value: {trade['v'].sum() * 1000:,.0f} USD "
          f"(= {trade['v'].sum() * 1000 / 1e12:,.2f} trillion USD)")
    print(f"World total quantity (rows with q): {trade['q'].sum():,.0f} tonnes "
          f"(= {trade['q'].sum() / 1e9:,.2f} billion t)")
    print(f"Rows with missing q: {missing_q.sum():,} = {100 * missing_q.mean():.2f}% of rows "
          f"({100 * trade.loc[missing_q, 'v'].sum() / trade['v'].sum():.2f}% of value)")
    print(f"\nCountry-codes file: {codes_member}: {len(codes)} rows, "
          f"columns {list(codes.columns)}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    config = load_config()
    baci, http = config["baci"], config["http"]
    raw_dir = PROJECT_ROOT / config["paths"]["raw_dir"] / "baci"
    raw_dir.mkdir(parents=True, exist_ok=True)

    zip_path = get_baci_zip(baci, raw_dir, http)
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
    year_member = year_file(names, baci)
    codes_member = country_codes_file(names)

    trade = read_trade(zip_path, year_member)
    codes = read_country_codes(zip_path, codes_member)
    print_checkpoint(trade, codes, names, year_member, codes_member)


if __name__ == "__main__":
    main()
