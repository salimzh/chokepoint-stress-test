"""
Download the CEPII Gravity database and extract land borders (for SPEC.md §3.1).

Why we need it
--------------
Trade between neighbours (e.g. Canada - USA, Germany - Poland) goes mostly by
road, rail or pipeline, not by sea. The demand step drops those country pairs
(config.yaml -> land_pairs). Rule 1 needs to know which countries share a
land border: the Gravity variable  contig = 1.

What this script does
---------------------
1. Downloads Gravity_csv_V202211.zip into data/raw/gravity/ (only once).
2. Reads the big CSV (1.25 GB, 1948-2021) in pieces of 2 million rows and
   keeps only the year in config.yaml (gravity.year = 2021, the last year).
3. Keeps pairs where both countries exist in that year and contig = 1.
   Gravity calls Taiwan TWN; BACI calls it S19 (config: gravity.iso3_to_baci).
4. Checks that the EU list in config.yaml equals Gravity's EU flag (eu_o).
5. Writes data/processed/contig_pairs.csv  (iso3_o, iso3_d): both directions.

Citation: Conte, M., Cotterlaz, P. and Mayer, T. (2022), "The CEPII Gravity
database", CEPII Working Paper 2022-05.

Run from the project folder:   python src/download_gravity.py
"""

import zipfile
from pathlib import Path

import pandas as pd

from download_baci import download_file, load_config

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHUNK_ROWS = 2_000_000
COLUMNS = ["year", "iso3_o", "iso3_d", "country_exists_o", "country_exists_d",
           "contig", "eu_o"]


# ---------------------------------------------------------------------------
# Downloading and reading
# ---------------------------------------------------------------------------
def get_gravity_zip(gravity: dict, raw_dir: Path, http: dict) -> Path:
    """Return the path of the Gravity zip, downloading it only if missing."""
    target = raw_dir / gravity["url"].rsplit("/", 1)[1]
    if target.exists():
        print(f"Gravity zip already cached: {target}")
        return target
    print(f"Downloading {gravity['url']}")
    try:
        download_file(gravity["url"], target, http)
    except Exception as error:
        raise SystemExit(f"\nGravity download FAILED: {error!r}\nPlease download "
                         f"{gravity['url']}\nby hand and save it as {target}, then rerun.")
    return target


def read_one_year(zip_path: Path, member: str, year: int) -> pd.DataFrame:
    """
    Read the rows of one year from the big CSV, a piece at a time
    (the whole file would not fit comfortably in memory).
    Stops if the file has a year later than `year`: then config is outdated.
    """
    kept, last_year = [], 0
    with zipfile.ZipFile(zip_path) as z, z.open(member) as f:
        for piece in pd.read_csv(f, usecols=COLUMNS, chunksize=CHUNK_ROWS):
            last_year = max(last_year, piece["year"].max())
            kept.append(piece[piece["year"] == year])
    if last_year != year:
        raise RuntimeError(f"Gravity's last year is {last_year}, config says gravity.year = {year}")
    return pd.concat(kept, ignore_index=True)


# ---------------------------------------------------------------------------
# Extracting what we need
# ---------------------------------------------------------------------------
def existing_pairs(rows: pd.DataFrame, iso3_to_baci: dict) -> pd.DataFrame:
    """
    Pairs of countries that both exist in the year, with BACI's codes.
    (Gravity also lists countries of the past, e.g. Sudan before 2011.)
    """
    exist = rows[(rows["country_exists_o"] == 1) & (rows["country_exists_d"] == 1)].copy()
    for column in ("iso3_o", "iso3_d"):
        exist[column] = exist[column].replace(iso3_to_baci)
    if exist.duplicated(subset=["iso3_o", "iso3_d"]).any():
        raise RuntimeError("Gravity: a country pair appears twice in one year")
    if exist["contig"].isna().any():
        raise RuntimeError("Gravity: contig is missing for some existing pairs")
    return exist


def check_eu_list(pairs: pd.DataFrame, eu: list) -> None:
    """Stop if config's EU list differs from Gravity's EU membership flag."""
    gravity_eu = set(pairs.loc[pairs["eu_o"] == 1, "iso3_o"])
    if gravity_eu != set(eu):
        raise RuntimeError(f"EU list differs from Gravity: only in config {sorted(set(eu) - gravity_eu)}, "
                           f"only in Gravity {sorted(gravity_eu - set(eu))}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    config = load_config()
    gravity = config["gravity"]
    raw_dir = PROJECT_ROOT / config["paths"]["raw_dir"] / "gravity"
    processed_dir = PROJECT_ROOT / config["paths"]["processed_dir"]
    raw_dir.mkdir(parents=True, exist_ok=True)

    zip_path = get_gravity_zip(gravity, raw_dir, config["http"])
    member = f"Gravity_{gravity['release']}.csv"
    pairs = existing_pairs(read_one_year(zip_path, member, gravity["year"]),
                           gravity["iso3_to_baci"])
    check_eu_list(pairs, config["land_pairs"]["eu"])

    contig = (pairs.loc[pairs["contig"] == 1, ["iso3_o", "iso3_d"]]
              .sort_values(["iso3_o", "iso3_d"]).reset_index(drop=True))
    contig.to_csv(processed_dir / "contig_pairs.csv", index=False)

    print("=" * 70)
    print(f"CEPII Gravity {gravity['release']}, year {gravity['year']}")
    print("=" * 70)
    print(f"Countries existing in {gravity['year']}: {pairs['iso3_o'].nunique()}")
    print(f"Ordered pairs with contig = 1: {len(contig)} (= {len(contig) // 2} borders)")
    print(f"EU list in config.yaml matches Gravity's eu_o flag: {len(config['land_pairs']['eu'])} members")
    print(f"Wrote {processed_dir / 'contig_pairs.csv'}")


if __name__ == "__main__":
    main()
