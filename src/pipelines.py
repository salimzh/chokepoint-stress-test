"""
Bypass pipelines: extra routes for crude oil that avoid a chokepoint (SPEC.md §3.8).

A pipeline links two regions, e.g. Saudi Arabia's East-West pipeline links GULF
(inside Hormuz) to REDSEA (Yanbu). Oil can then go

    origin --sea--> pipeline entry ==pipeline==> pipeline exit --sea--> destination

The sea legs are candidate routes from routes.csv (a leg is empty when the origin
IS the entry region, or the destination IS the exit region). Two pipelines can be
chained when the first one ends where the second one starts (East-West, then SUMED
from the Red Sea to the Mediterranean).

Rules:
  * a pipeline route never crosses a chokepoint that one of its pipelines bypasses
    (oil does not sail through Hormuz to reach a pipeline that avoids Hormuz);
  * for the same pipelines and the same chokepoints crossed, only the shortest
    combination of sea legs is kept (the longer ones cost more and are never chosen);
  * only crude oil (HS 2709, demand column `crude`; config pipelines.crude_only) may use them
    (the model drops the pipeline routes of every other pair).

Capacity: each capacity group (e.g. East-West + Abu Dhabi together) is one LP row,
written like a chokepoint: the group's name is added to the route's passages, and
    Cap[group] = million barrels per day x 1,000,000 x 365 / barrels per tonne.
Cost per tonne: the sea legs cost what any sea route costs, plus
    pipeline tariff (config) x number of pipelines used.
Time spent in the pipeline is not counted in the holding cost.

Run from the project folder:   python src/pipelines.py    (writes data/processed/pipeline_routes.csv)
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PREFIX = "pipeline_"          # passage names of the pipeline capacity groups start with this
FIRST_ROUTE_ID = 100          # pipeline route ids start here (sea routes use 0, 1, 2, ...)


def load_yaml(name: str) -> dict:
    """Read a YAML file from the project folder."""
    with open(PROJECT_ROOT / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def capacity(config: dict) -> pd.Series:
    """Tonnes per year of every capacity group: million b/d x 1e6 x days per year / barrels per tonne."""
    pipes = config["pipelines"]
    days = config["capacity"]["days_per_year"]
    return pd.Series({PREFIX + group: mbd * 1e6 * days / pipes["barrels_per_tonne"]
                      for group, mbd in pipes["capacity_million_bpd"].items()}, dtype=float)


def chains(links: dict, max_chain: int) -> list:
    """Every sequence of pipelines (names) where each one starts where the previous one ends."""
    found = [(name,) for name in links]
    frontier = list(found)
    while frontier:
        longer = [chain + (name,) for chain in frontier for name in links
                  if name not in chain and links[chain[-1]]["to"] == links[name]["from"]
                  and len(chain) < max_chain]
        found += longer
        frontier = longer
    return found


def sea_legs(routes: pd.DataFrame, start: str, end: str, forbidden: set) -> list:
    """Candidate sea legs start -> end that avoid the forbidden passages: (length, days, passages)."""
    if start == end:
        return [(0.0, 0.0, frozenset())]
    rows = routes[(routes["o"] == start) & (routes["d"] == end)]
    legs = []
    for r in rows.itertuples():
        passages = frozenset(p for p in r.passages.split(";") if p)
        if not passages & forbidden:
            legs.append((r.length_nm, r.sail_days, passages))
    return legs


def pipeline_routes(routes: pd.DataFrame, config: dict) -> pd.DataFrame:
    """All pipeline routes, in the format of routes.csv plus a column `pipeline` (e.g. 'eastwest+sumed')."""
    pipes = config["pipelines"]
    links = pipes["links"]
    regions = sorted(set(routes["o"]) | set(routes["d"]))
    rows = []
    for chain in chains(links, pipes["max_chain"]):
        entry, exit_ = links[chain[0]]["from"], links[chain[-1]]["to"]
        forbidden = {p for name in chain for p in links[name]["bypasses"]}
        groups = frozenset(PREFIX + links[name]["group"] for name in chain)
        for o in regions:
            if o == exit_:
                continue
            first_legs = sea_legs(routes, o, entry, forbidden)
            for d in regions:
                if d in (o, entry):
                    continue
                best = {}  # passages crossed -> shortest (length, days)
                for f_len, f_days, f_pass in first_legs:
                    for l_len, l_days, l_pass in sea_legs(routes, exit_, d, forbidden):
                        passages = f_pass | l_pass | groups
                        if passages not in best or f_len + l_len < best[passages][0]:
                            best[passages] = (f_len + l_len, f_days + l_days)
                for passages, (length, days) in best.items():
                    rows.append({"o": o, "d": d, "length_nm": round(length, 1),
                                 "passages": ";".join(sorted(passages)), "sail_days": round(days, 2),
                                 "pipeline": "+".join(chain)})
    table = pd.DataFrame(rows, columns=["o", "d", "length_nm", "passages", "sail_days", "pipeline"])
    table["route_id"] = FIRST_ROUTE_ID + table.groupby(["o", "d"]).cumcount()
    return table[["o", "d", "route_id", "length_nm", "passages", "sail_days", "pipeline"]]


def with_pipeline_routes(routes: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Sea routes (pipeline = '') followed by the pipeline routes, if config has pipelines."""
    sea = routes.assign(pipeline="") if "pipeline" not in routes else routes
    if not config.get("pipelines"):
        return sea
    return pd.concat([sea, pipeline_routes(sea[sea["pipeline"] == ""], config)], ignore_index=True)


def already_in_baseline(config: dict) -> pd.DataFrame:
    """
    Crude oil exports that the baseline already ships from the pipelines' exit regions:
    Saudi exports from REDSEA and UAE exports from OMAN (BACI tonnes, before the scale factor).
    Part of the pipelines' capacity carries these tonnes in reality, so the bypass room is overstated.
    """
    countries = pd.read_csv(PROJECT_ROOT / config["paths"]["processed_dir"] / "demand_countries.csv",
                            keep_default_na=False)
    crude = countries[countries["crude"].astype(str) == "True"]  # read without NA parsing: text True/False
    rows = []
    for iso3, region in (("SAU", "REDSEA"), ("ARE", "OMAN")):
        part = crude[(crude["iso3_o"] == iso3) & (crude["o"] == region)]
        rows.append({"exporter": iso3, "from_region": region, "Mt": part["tonnes"].sum() / 1e6})
    return pd.DataFrame(rows)


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = load_yaml("config.yaml")
    processed = PROJECT_ROOT / config["paths"]["processed_dir"]
    routes = pd.read_csv(processed / "routes.csv", keep_default_na=False)
    table = pipeline_routes(routes, config)
    table.to_csv(processed / "pipeline_routes.csv", index=False)
    print("Pipeline capacity groups (Mt per year):")
    print((capacity(config) / 1e6).round(1).to_string())
    print(f"\nPipeline routes: {len(table)} over {len(table[['o', 'd']].drop_duplicates())} region pairs")
    pairs = table.assign(pair=table["o"] + "-" + table["d"])
    print(pairs.groupby("pipeline").agg(routes=("pair", "size"), region_pairs=("pair", "nunique")).to_string())
    print("\nExample, GULF -> EU_N:")
    print(table[(table["o"] == "GULF") & (table["d"] == "EU_N")].to_string(index=False))
    print("\nCrude exports the baseline already ships from the pipelines' exit regions (BACI Mt, unscaled):")
    print(already_in_baseline(config).round(1).to_string(index=False))
    print(f"\nWrote {processed / 'pipeline_routes.csv'}")


if __name__ == "__main__":
    main()
