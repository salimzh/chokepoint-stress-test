"""
Regions and the country -> region mapping (SPEC.md §2.1-2.2).

Why we need this
----------------
BACI trade is between COUNTRIES, but our network model ships cargo between
REGIONS (each represented by one port). So every country's trade must be
given to one or more regions:
  - most countries: weight 1 on the region of their main seaport;
  - countries with several coasts (USA, China, ...): their trade is shared
    out with weights  w_1 + w_2 + ... = 1  (config.yaml -> country_splits);
  - landlocked countries: the region of their gateway port (landlocked=True).

How the split weights are measured (IMF PortWatch port volumes)
---------------------------------------------------------------
  1. Every port of a split country gets the candidate region whose port is
     CLOSEST BY SEA (searoute distance in nautical miles).
  2. Exports and imports get their own weights (human decision after the
     demand summary, Phase 3), because a coast can mainly load or mainly unload:
        export weight(country, region) = E(region) / E(all ports of the country)
        import weight(country, region) = I(region) / I(all ports of the country)
     where E = 2024 export tonnes and I = 2024 import tonnes of the ports.
  Example: if US Gulf ports load 70% of all US export tonnes but unload 30%
  of US import tonnes, then US exports leave 70% from US_G and US imports
  arrive 30% in US_G.

Inputs:  regions.yaml, config.yaml, BACI country list,
         data/processed/ports.csv and port_volumes.csv (src/download_portwatch.py).
Output:  data/processed/country_to_region.csv
             (iso3, region, weight_export, weight_import, landlocked, note)
         data/processed/split_ports.csv  (each port of a split country, its region)

Run from the project folder:   python src/regions.py
"""

import sys
import zipfile
from pathlib import Path

import pandas as pd
import yaml

from download_baci import baci_url, read_country_codes
from routes import region_points, shortest_route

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
def split_country_ports(config: dict) -> pd.DataFrame:
    """Ports of the split countries with their location and 2024 tonnes."""
    processed = PROJECT_ROOT / config["paths"]["processed_dir"]
    volumes = pd.read_csv(processed / "port_volumes.csv")
    places = pd.read_csv(processed / "ports.csv", usecols=["portid", "lat", "lon"])
    ports = volumes.merge(places, on="portid", how="left")
    if ports[["lat", "lon"]].isna().any().any():
        raise RuntimeError("Some ports with volumes have no location in ports.csv")
    ports["volume_t"] = ports["import_t"] + ports["export_t"]
    return ports[ports["volume_t"] > 0].reset_index(drop=True)


def nearest_region_by_sea(lon: float, lat: float, candidates: list, points: dict,
                          always: frozenset) -> tuple:
    """
    Sea distance (nm) from a port to each candidate region port; return the
    nearest region and a readable list of all distances.
    """
    distance = {}
    for region in candidates:
        route = shortest_route([lon, lat], points[region], always)
        distance[region] = route["length_nm"] if route else float("inf")
    nearest = min(distance, key=distance.get)
    if distance[nearest] == float("inf"):
        raise RuntimeError(f"No sea route from port at ({lat}, {lon}) to {candidates}")
    text = "; ".join(f"{r} {d:,.0f}" for r, d in distance.items())
    return nearest, distance[nearest], text


def assign_ports(ports: pd.DataFrame, splits: dict, points: dict, always: frozenset) -> pd.DataFrame:
    """Give every port of a split country its nearest candidate region (by sea)."""
    results = [nearest_region_by_sea(p.lon, p.lat, splits[p.iso3], points, always)
               for p in ports.itertuples()]
    return ports.assign(region=[r[0] for r in results],
                        sea_nm=[round(r[1], 1) for r in results],
                        sea_nm_to_candidates=[r[2] for r in results])


def split_weights(assigned: pd.DataFrame) -> pd.DataFrame:
    """
    One row per (split country, region) with
        weight_export = export tonnes of the country's ports in that region
                        / export tonnes of all the country's ports,
        weight_import = the same with import tonnes.
    Regions with no port get no row.
    """
    tonnes = assigned.groupby(["iso3", "region"])[["export_t", "import_t"]].sum()
    shares = tonnes / tonnes.groupby(level="iso3").transform("sum")
    return (shares.rename(columns={"export_t": "weight_export", "import_t": "weight_import"})
            .reset_index())


def single_region_rows(countries: dict) -> pd.DataFrame:
    """One row with export and import weight 1 for each country listed under a region."""
    return pd.DataFrame([{"iso3": iso3, "region": region, "weight_export": 1.0, "weight_import": 1.0}
                         for region, members in countries.items()
                         for iso3 in (members or [])])


def note_for(iso3: str, landlocked: dict, notes: dict, splits: dict) -> str:
    """Explanation shown in the CSV: gateway, special case or split."""
    parts = []
    if iso3 in splits:
        parts.append("Split over several coasts; weights = shares of the country's 2024 "
                     "port export / import tonnes (IMF PortWatch) in this region "
                     "(see split_ports.csv).")
    parts.append(landlocked.get(iso3, ""))
    parts.append(notes.get(iso3, ""))
    return " ".join(p for p in parts if p)


def build_table(mapping: dict, splits: dict, weights: pd.DataFrame) -> pd.DataFrame:
    """Combine single-region countries and split countries into one table."""
    table = pd.concat([single_region_rows(mapping["countries"]), weights], ignore_index=True)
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
    for column in ("weight_export", "weight_import"):
        sums = table.groupby("iso3")[column].sum()
        bad = sums[(sums - 1).abs() > WEIGHT_TOLERANCE]
        if len(bad):
            raise RuntimeError(f"{column} does not add up to 1: {bad.to_dict()}")
    explained = set(mapping.get("landlocked") or {}) | set(mapping.get("notes") or {})
    extra = sorted(explained - set(table["iso3"]))
    if extra:
        raise RuntimeError(f"landlocked/notes entries for unmapped countries: {extra}")


# ---------------------------------------------------------------------------
# Checkpoint report
# ---------------------------------------------------------------------------
def print_split_summary(assigned: pd.DataFrame, weights: pd.DataFrame) -> None:
    """Per split country and region: export and import weight, ports, biggest ports."""
    print("Split countries (weights from 2024 PortWatch port tonnes, ports assigned by sea distance):")
    for row in weights.itertuples():
        group = assigned[(assigned["iso3"] == row.iso3) & (assigned["region"] == row.region)]
        top = group.nlargest(2, "volume_t")
        print(f"  {row.iso3} {row.region:6s} export {row.weight_export:.3f}  import "
              f"{row.weight_import:.3f}  ports {len(group):3d}  largest: "
              + ", ".join(f"{t.portname} ({t.export_t / 1e6:,.0f} Mt out, {t.import_t / 1e6:,.0f} Mt in)"
                          for t in top.itertuples()))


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
    processed = PROJECT_ROOT / config["paths"]["processed_dir"]

    points = region_points(mapping["regions"])
    always = frozenset(config["routing"]["always_restricted"])
    assigned = assign_ports(split_country_ports(config), splits, points, always)
    assigned.to_csv(processed / "split_ports.csv", index=False)

    weights = split_weights(assigned)
    table = build_table(mapping, splits, weights)
    check_table(table, mapping, splits)
    baci_iso3 = baci_trading_countries(config)
    table.to_csv(processed / "country_to_region.csv", index=False)
    print_summary(table, baci_iso3, splits)
    print_split_summary(assigned, weights)
    print(f"\nWrote {len(table)} rows to {processed / 'country_to_region.csv'}")


if __name__ == "__main__":
    main()
