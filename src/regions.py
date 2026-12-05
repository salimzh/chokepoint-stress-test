"""
Regions and the country -> region mapping (SPEC.md §2.1-2.2).

Why we need this
----------------
BACI trade is between COUNTRIES, but our network model ships cargo between
REGIONS (each represented by one port). So every country's trade must be
given to one or more regions:
  - most countries: weight 1 on the region of their main seaport;
  - countries with several coasts (USA, China, ...): their trade is shared
    out with weights  w_1 + w_2 + ... = 1  (config.yaml -> country_splits).
    Example: USA with weights 1/3, 1/3, 1/3 sends a third of each US flow
    through US_E, a third through US_G and a third through US_W;
  - landlocked countries: the region of their gateway port (landlocked=True).

Inputs:  regions.yaml, config.yaml (country_splits), BACI country list.
Output:  data/processed/country_to_region.csv
         columns  iso3, region, weight, landlocked, note

Run from the project folder:   python src/regions.py
"""

import sys
import zipfile
from pathlib import Path

import pandas as pd
import yaml

from download_baci import baci_url, read_country_codes

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEIGHT_TOLERANCE = 1e-9


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def load_yaml(name: str) -> dict:
    """Read a YAML file from the project folder."""
    with open(PROJECT_ROOT / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def baci_trading_countries(config: dict) -> set:
    """
    ISO3 codes of every country that exports or imports in the BACI year
    we use. These are the countries that need a region.
    """
    baci = config["baci"]
    zip_path = PROJECT_ROOT / config["paths"]["raw_dir"] / "baci" / baci_url(baci).rsplit("/", 1)[1]
    year_file = f"BACI_{baci['hs_version']}_Y{baci['year']}_{baci['release']}.csv"
    with zipfile.ZipFile(zip_path) as z, z.open(year_file) as f:
        flows = pd.read_csv(f, usecols=["i", "j"])
    codes = read_country_codes(zip_path, f"country_codes_{baci['release']}.csv")
    used = set(flows["i"]) | set(flows["j"])
    return set(codes.loc[codes["country_code"].isin(used), "country_iso3"])


# ---------------------------------------------------------------------------
# Building the table
# ---------------------------------------------------------------------------
def normalized(shares: dict) -> dict:
    """
    Turn relative shares into weights that add up to 1:
        w_r = share_r / (sum of all shares)
    Example: {US_E: 1, US_G: 1, US_W: 1} -> each weight = 1/3.
    """
    total = sum(shares.values())
    return {region: share / total for region, share in shares.items()}


def single_region_rows(countries: dict) -> list:
    """One row with weight 1 for each country listed under a region."""
    return [{"iso3": iso3, "region": region, "weight": 1.0}
            for region, members in countries.items()
            for iso3 in (members or [])]


def split_rows(splits: dict) -> list:
    """Several rows (one per region) for each country split over coasts."""
    return [{"iso3": iso3, "region": region, "weight": weight}
            for iso3, shares in splits.items()
            for region, weight in normalized(shares).items()]


def note_for(iso3: str, landlocked: dict, notes: dict, splits: dict) -> str:
    """Explanation shown in the CSV: gateway, special case or split."""
    parts = []
    if iso3 in splits:
        parts.append("Split over several coasts; weights are an ASSUMPTION "
                     "(config.yaml country_splits).")
    parts.append(landlocked.get(iso3, ""))
    parts.append(notes.get(iso3, ""))
    return " ".join(p for p in parts if p)


def build_table(mapping: dict, splits: dict) -> pd.DataFrame:
    """Combine single-region countries and split countries into one table."""
    table = pd.DataFrame(single_region_rows(mapping["countries"]) + split_rows(splits))
    landlocked = mapping.get("landlocked") or {}
    notes = mapping.get("notes") or {}
    table["landlocked"] = table["iso3"].isin(landlocked.keys())
    table["note"] = [note_for(c, landlocked, notes, splits) for c in table["iso3"]]
    return table.sort_values(["iso3", "region"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------
def check_table(table: pd.DataFrame, mapping: dict, splits: dict) -> None:
    """
    Stop on any inconsistency:
      - a country listed under a region AND split (or under two regions),
      - an unknown region code,
      - weights of a country not adding up to 1,
      - a landlocked/notes entry for a country that is not mapped.
    """
    listed = [c for members in mapping["countries"].values() for c in (members or [])]
    repeated = sorted({c for c in listed if listed.count(c) > 1} | (set(listed) & set(splits)))
    if repeated:
        raise RuntimeError(f"Countries assigned more than once: {repeated}")
    unknown = sorted(set(table["region"]) - set(mapping["regions"]))
    if unknown:
        raise RuntimeError(f"Unknown region codes: {unknown}")
    sums = table.groupby("iso3")["weight"].sum()
    bad = sums[(sums - 1).abs() > WEIGHT_TOLERANCE]
    if len(bad):
        raise RuntimeError(f"Weights do not add up to 1: {bad.to_dict()}")
    explained = set(mapping.get("landlocked") or {}) | set(mapping.get("notes") or {})
    extra = sorted(explained - set(table["iso3"]))
    if extra:
        raise RuntimeError(f"landlocked/notes entries for unmapped countries: {extra}")


# ---------------------------------------------------------------------------
# Checkpoint report
# ---------------------------------------------------------------------------
def print_summary(table: pd.DataFrame, baci_iso3: set, splits: dict) -> None:
    """Coverage against BACI, countries per region, splits and landlocked."""
    mapped = set(table["iso3"])
    print("=" * 70)
    print("COUNTRY -> REGION MAPPING")
    print("=" * 70)
    print(f"Countries mapped: {len(mapped)}; BACI trading countries: {len(baci_iso3)}")
    print(f"BACI countries WITHOUT a region: {sorted(baci_iso3 - mapped) or 'none'}")
    print(f"Mapped countries not in BACI: {sorted(mapped - baci_iso3) or 'none'}")
    print(f"Landlocked (gateway region): {table.loc[table['landlocked'], 'iso3'].nunique()}")
    print("Split countries (weights):")
    for iso3 in splits:
        rows = table[table["iso3"] == iso3]
        print(f"  {iso3}: " + ", ".join(f"{r.region} {r.weight:.3f}" for r in rows.itertuples()))
    per_region = table.groupby("region")["iso3"].apply(lambda s: ", ".join(sorted(s)))
    print("Countries per region (split countries appear in each of their regions):")
    for region, members in per_region.items():
        print(f"  {region:7s} ({members.count(',') + 1:2d}): {members}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = load_yaml("config.yaml")
    mapping = load_yaml(config["regions_file"])
    splits = config["country_splits"]

    table = build_table(mapping, splits)
    check_table(table, mapping, splits)
    baci_iso3 = baci_trading_countries(config)
    out = PROJECT_ROOT / config["paths"]["processed_dir"] / "country_to_region.csv"
    table.to_csv(out, index=False)
    print_summary(table, baci_iso3, splits)
    print(f"\nWrote {len(table)} rows to {out}")


if __name__ == "__main__":
    main()
