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
  2. weight(country, region) = V(region) / V(all ports of the country),
     where V = 2024 import + export tonnes of the ports.
  Example: if US Gulf ports handle 45% of all US port tonnes, w(USA, US_G) = 0.45.

Inputs:  regions.yaml, config.yaml, BACI country list,
         data/processed/ports.csv and port_volumes.csv (src/download_portwatch.py).
Output:  data/processed/country_to_region.csv  (iso3, region, weight, landlocked, note)
         data/processed/split_ports.csv        (each port of a split country, its region)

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


def split_weights(assigned: pd.DataFrame) -> dict:
    """
    weight(country, region) = tonnes of the country's ports in that region
                              / tonnes of all the country's ports.
    Returns {iso3: {region: weight}}; regions with no port get no row.
    """
    tonnes = assigned.groupby(["iso3", "region"])["volume_t"].sum()
    shares = tonnes / tonnes.groupby(level="iso3").transform("sum")
    return {iso3: group.droplevel("iso3").to_dict() for iso3, group in shares.groupby(level="iso3")}


def single_region_rows(countries: dict) -> list:
    """One row with weight 1 for each country listed under a region."""
    return [{"iso3": iso3, "region": region, "weight": 1.0}
            for region, members in countries.items()
            for iso3 in (members or [])]


def split_rows(weights: dict) -> list:
    """Several rows (one per region) for each country split over coasts."""
    return [{"iso3": iso3, "region": region, "weight": weight}
            for iso3, shares in weights.items()
            for region, weight in shares.items()]


def note_for(iso3: str, landlocked: dict, notes: dict, splits: dict) -> str:
    """Explanation shown in the CSV: gateway, special case or split."""
    parts = []
    if iso3 in splits:
        parts.append("Split over several coasts; weight = share of the country's 2024 "
                     "port tonnes (IMF PortWatch) in this region (see split_ports.csv).")
    parts.append(landlocked.get(iso3, ""))
    parts.append(notes.get(iso3, ""))
    return " ".join(p for p in parts if p)


def build_table(mapping: dict, splits: dict, weights: dict) -> pd.DataFrame:
    """Combine single-region countries and split countries into one table."""
    table = pd.DataFrame(single_region_rows(mapping["countries"]) + split_rows(weights))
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
def print_split_summary(assigned: pd.DataFrame) -> None:
    """Per split country and region: weight, number of ports, biggest port."""
    print("Split countries (weights from 2024 PortWatch port tonnes, ports assigned by sea distance):")
    for (iso3, region), group in assigned.groupby(["iso3", "region"]):
        share = group["volume_t"].sum() / assigned.loc[assigned["iso3"] == iso3, "volume_t"].sum()
        top = group.nlargest(2, "volume_t")
        print(f"  {iso3} {region:6s} weight {share:.3f}  ports {len(group):3d}  "
              f"largest: " + ", ".join(f"{t.portname} ({t.volume_t / 1e6:,.0f} Mt)"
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

    table = build_table(mapping, splits, split_weights(assigned))
    check_table(table, mapping, splits)
    baci_iso3 = baci_trading_countries(config)
    table.to_csv(processed / "country_to_region.csv", index=False)
    print_summary(table, baci_iso3, splits)
    print_split_summary(assigned)
    print(f"\nWrote {len(table)} rows to {processed / 'country_to_region.csv'}")


if __name__ == "__main__":
    main()
