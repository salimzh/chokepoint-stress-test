"""
Demand: how many tonnes (and dollars) of goods travel by sea between each
pair of regions in one year, by commodity class (SPEC.md §3.1 and §3.6).

Steps
-----
1. BACI 2024 trade flows: exporter i, importer j, product k,
   value v (thousand USD), quantity q (tonnes).
2. Missing tonnes. Some flows have a value but no quantity. We estimate
       q = value / (typical value per tonne of the same HS2 chapter),
   where "typical" = the MEDIAN value per tonne of all flows of that chapter
   that do have a quantity. (HS2 chapter = first 2 digits of the product
   code, e.g. 27 = mineral fuels, 85 = electrical machinery.)
   Example: a flow of 1,000,000 USD in a chapter whose median is 2,000 USD/t
   gets q = 1,000,000 / 2,000 = 500 tonnes.
3. Commodity classes (config.yaml -> commodity_classes). Every product goes
   to the class whose code list contains the LONGEST beginning of its code:
       270900 crude oil  -> "27"   -> liquid_bulk
       270112 coal       -> "2701" -> dry_bulk   (4 digits beat 2)
       847130 laptops    -> no list -> general
   Products that are not cargo (config.yaml -> not_seaborne, electricity) are dropped.
4. Add up all products: one row per (exporter a, importer b, class g).
5. Land rules (config.yaml -> land_pairs). Drop a country pair if
     - the two countries share a land border (CEPII Gravity contig = 1), or
     - both are in the EU, or
     - both are in the Eurasian Economic Union (EAEU).
   Trade of these pairs goes mostly by road, rail or pipeline.
   A few neighbours trade port-to-port by sea (land_pairs.sea_exceptions,
   e.g. India - China across the Himalayas); they are kept.
6. Countries -> regions, with the weights of country_to_region.csv. The
   exporter's trade leaves from its regions with EXPORT weights we, the
   importer's arrives in its regions with IMPORT weights wi:
       tonnes(r, s, g) = sum over country pairs (a, b) of  tonnes(a, b, g) x we(a, r) x wi(b, s)
   Most countries have one region with weight 1; split countries have several
   regions whose weights add up to 1, so no tonne is lost or created.
7. Drop pairs inside one region (r = s): no long sea voyage, no chokepoint.
8. Write data/processed/demand.csv:
       o, d, class, tonnes, value_usd, value_per_tonne_usd

Run from the project folder:   python src/demand.py
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

from download_baci import baci_url, read_country_codes, read_trade

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RULES = {"contiguous": "land border (Gravity contig = 1)",
         "intra_eu": "both in the EU",
         "intra_eaeu": "both in the EAEU"}
GENERAL = "general"


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def load_yaml(name: str) -> dict:
    """Read a YAML file from the project folder."""
    with open(PROJECT_ROOT / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_baci(config: dict) -> tuple:
    """The BACI trade flows of the configured year and the country-code table."""
    baci = config["baci"]
    zip_path = PROJECT_ROOT / config["paths"]["raw_dir"] / "baci" / baci_url(baci).rsplit("/", 1)[1]
    trade = read_trade(zip_path, f"BACI_{baci['hs_version']}_Y{baci['year']}_{baci['release']}.csv")
    codes = read_country_codes(zip_path, f"country_codes_{baci['release']}.csv")
    return trade, codes


# ---------------------------------------------------------------------------
# Step 2: missing tonnes
# ---------------------------------------------------------------------------
def impute_missing_tonnes(trade: pd.DataFrame) -> tuple:
    """
    Fill missing q with  value / median value-per-tonne of the HS2 chapter.

    Returns (trade with new columns usd, chapter, tonnes, imputed;
             median USD per tonne of each chapter).
    """
    usd = trade["v"] * 1000                      # v is in thousand USD
    chapter = trade["k"].str.slice(0, 2)
    known = trade["q"].notna()
    unit_value = usd[known] / trade.loc[known, "q"]                 # USD per tonne
    median = unit_value.groupby(chapter[known]).median()
    estimate = usd / chapter.map(median)
    filled = trade.assign(usd=usd, chapter=chapter, imputed=~known,
                          tonnes=trade["q"].fillna(estimate))
    if filled["tonnes"].isna().any():
        raise RuntimeError("Some flows still have no tonnes after imputation")
    return filled, median


# ---------------------------------------------------------------------------
# Step 3: commodity classes
# ---------------------------------------------------------------------------
def class_of(product: str, classes: dict) -> str:
    """The class whose list holds the longest beginning of `product`; 'general' if none."""
    best, best_length = GENERAL, 0
    for name, prefixes in classes.items():
        for prefix in prefixes:
            if product.startswith(prefix) and len(prefix) > best_length:
                best, best_length = name, len(prefix)
    return best


def add_classes(trade: pd.DataFrame, classes: dict) -> pd.DataFrame:
    """Column `class` for every flow (each distinct product is classified once)."""
    lookup = {k: class_of(k, classes) for k in trade["k"].unique()}
    return trade.assign(**{"class": trade["k"].map(lookup)})


def is_not_seaborne(trade: pd.DataFrame, prefixes: list) -> pd.Series:
    """True for flows of products that are not cargo (e.g. electricity)."""
    hit = pd.Series(False, index=trade.index)
    for prefix in prefixes:
        hit |= trade["k"].str.startswith(prefix)
    return hit


# ---------------------------------------------------------------------------
# Step 4: country pairs
# ---------------------------------------------------------------------------
def country_pairs(trade: pd.DataFrame, codes: pd.DataFrame) -> pd.DataFrame:
    """Sum all products: one row per (exporter, importer, class) with ISO3 codes."""
    trade = trade.assign(tonnes_imputed=trade["tonnes"].where(trade["imputed"], 0.0))
    pairs = (trade.groupby(["i", "j", "class"])[["usd", "tonnes", "tonnes_imputed"]].sum()
             .reset_index().rename(columns={"usd": "value_usd"}))
    iso3 = codes.set_index("country_code")["country_iso3"]
    pairs["iso3_o"], pairs["iso3_d"] = pairs["i"].map(iso3), pairs["j"].map(iso3)
    if pairs[["iso3_o", "iso3_d"]].isna().any().any():
        raise RuntimeError("Some BACI country codes have no ISO3 code")
    return pairs.drop(columns=["i", "j"])


# ---------------------------------------------------------------------------
# Step 5: land rules
# ---------------------------------------------------------------------------
def land_borders(contig: pd.DataFrame, sea_exceptions: list) -> set:
    """
    Country pairs (a, b) that count as neighbours for rule 1: Gravity contig = 1,
    minus the sea exceptions (pairs whose border is no trade route), both directions.
    """
    borders = set(zip(contig["iso3_o"], contig["iso3_d"]))
    exceptions = {(a, b) for a, b in sea_exceptions} | {(b, a) for a, b in sea_exceptions}
    if not exceptions <= borders:
        raise RuntimeError(f"Sea exceptions that are not land borders: {sorted(exceptions - borders)}")
    return borders - exceptions


def flag_land_pairs(pairs: pd.DataFrame, contig: pd.DataFrame, land: dict) -> pd.DataFrame:
    """Add one True/False column per land rule, and `land` = any rule applies."""
    exceptions = land.get("sea_exceptions") or []
    borders = land_borders(contig, exceptions)
    kept = {(a, b) for a, b in exceptions} | {(b, a) for a, b in exceptions}
    flagged = pairs.assign(
        sea_exception=[(a, b) in kept for a, b in zip(pairs["iso3_o"], pairs["iso3_d"])],
        contiguous=[(a, b) in borders for a, b in zip(pairs["iso3_o"], pairs["iso3_d"])],
        intra_eu=pairs["iso3_o"].isin(land["eu"]) & pairs["iso3_d"].isin(land["eu"]),
        intra_eaeu=pairs["iso3_o"].isin(land["eaeu"]) & pairs["iso3_d"].isin(land["eaeu"]))
    if not land["contiguous"]:
        flagged["contiguous"] = False
    flagged["land"] = flagged[list(RULES)].any(axis=1)
    return flagged


def land_rule_table(pairs: pd.DataFrame, world_t: float, world_v: float) -> pd.DataFrame:
    """
    Share of world tonnes and value removed, per rule.
      'alone'     = everything the rule matches (overlaps counted in each rule),
      'only this' = matched by this rule and by no other rule.
    The last row 'any rule' is what is really removed (no double counting).
    `pairs` counts country pairs (all classes together).
    """
    others = {rule: pairs[[r for r in RULES if r != rule]].any(axis=1) for rule in RULES}
    rows = []
    for rule, text in list(RULES.items()) + [("land", "any rule (removed)")]:
        hit = pairs[rule]
        only = hit & ~others[rule] if rule in RULES else hit
        rows.append({"rule": text,
                     "pairs": len(pairs.loc[hit, ["iso3_o", "iso3_d"]].drop_duplicates()),
                     "tonnes_%": 100 * pairs.loc[hit, "tonnes"].sum() / world_t,
                     "value_%": 100 * pairs.loc[hit, "value_usd"].sum() / world_v,
                     "only_this_tonnes_%": 100 * pairs.loc[only, "tonnes"].sum() / world_t,
                     "only_this_value_%": 100 * pairs.loc[only, "value_usd"].sum() / world_v})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Steps 6-7: regions
# ---------------------------------------------------------------------------
def to_region_pairs(pairs: pd.DataFrame, mapping: pd.DataFrame) -> pd.DataFrame:
    """
    Share every country pair out to region pairs:
        tonnes(r, s) = tonnes(a, b) x we(a, r) x wi(b, s)   (same for value),
    we = export weight of the exporter a, wi = import weight of the importer b.
    """
    missing = (set(pairs["iso3_o"]) | set(pairs["iso3_d"])) - set(mapping["iso3"])
    if missing:
        raise RuntimeError(f"Countries without a region: {sorted(missing)}")
    exporters = mapping[["iso3", "region", "weight_export"]].set_axis(["iso3_o", "o", "w_o"], axis=1)
    importers = mapping[["iso3", "region", "weight_import"]].set_axis(["iso3_d", "d", "w_d"], axis=1)
    shared = pairs.merge(exporters, on="iso3_o").merge(importers, on="iso3_d")
    share = shared["w_o"] * shared["w_d"]
    for column in ("tonnes", "value_usd", "tonnes_imputed"):
        shared[column] = shared[column] * share
    return shared


def demand_table(shared: pd.DataFrame) -> pd.DataFrame:
    """Sum over country pairs: one row per region pair and class (o, d, class), o != d."""
    between = shared[shared["o"] != shared["d"]]
    demand = between.groupby(["o", "d", "class"])[["tonnes", "value_usd"]].sum().reset_index()
    demand["value_per_tonne_usd"] = demand["value_usd"] / demand["tonnes"]
    return demand


def pair_totals(demand: pd.DataFrame) -> pd.DataFrame:
    """All classes together: one row per region pair, in Mt, bn USD and USD/t."""
    pairs = demand.groupby(["o", "d"])[["tonnes", "value_usd"]].sum().reset_index()
    return pd.DataFrame({"o": pairs["o"], "d": pairs["d"], "Mt": pairs["tonnes"] / 1e6,
                         "bn_usd": pairs["value_usd"] / 1e9,
                         "usd_per_t": pairs["value_usd"] / pairs["tonnes"]})


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def pct(part: float, whole: float) -> str:
    """'12.34%'."""
    return f"{100 * part / whole:.2f}%"


def print_imputation(trade: pd.DataFrame, median: pd.Series) -> None:
    """Share of flows, value and tonnes with an imputed quantity; main chapters."""
    imp = trade[trade["imputed"]]
    print(f"\nMissing q imputed (HS2 median value per tonne): {len(imp):,} flows = "
          f"{pct(len(imp), len(trade))} of flows, {pct(imp['usd'].sum(), trade['usd'].sum())} of value, "
          f"{pct(imp['tonnes'].sum(), trade['tonnes'].sum())} of tonnes")
    by_chapter = imp.groupby("chapter").agg(value_bn=("usd", "sum"), tonnes_mt=("tonnes", "sum"))
    by_chapter = by_chapter.assign(value_bn=by_chapter["value_bn"] / 1e9,
                                   tonnes_mt=by_chapter["tonnes_mt"] / 1e6,
                                   median_usd_per_t=median.reindex(by_chapter.index))
    print("  chapters with the most imputed tonnes:")
    print(by_chapter.nlargest(6, "tonnes_mt").round(1).to_string().replace("\n", "\n    "))


def print_land_rules(pairs: pd.DataFrame, world_t: float, world_v: float) -> None:
    """Per-rule shares and the largest removed pairs (all classes together)."""
    print("\nLand rules (share of world BACI tonnes and value):")
    print(land_rule_table(pairs, world_t, world_v).round(2).to_string(index=False))
    by_pair = pairs.groupby(["iso3_o", "iso3_d"]).agg(
        tonnes=("tonnes", "sum"), value_usd=("value_usd", "sum"), sea_exception=("sea_exception", "any"),
        **{rule: (rule, "any") for rule in list(RULES) + ["land"]}).reset_index()
    kept = by_pair[by_pair["sea_exception"]]
    print(f"  Sea exceptions KEPT although neighbours: "
          + ", ".join(f"{r.iso3_o}->{r.iso3_d} {r.tonnes / 1e6:.1f} Mt" for r in kept.itertuples())
          + f"  (total {pct(kept['tonnes'].sum(), world_t)} of tonnes, "
          f"{pct(kept['value_usd'].sum(), world_v)} of value)")
    print("\n  Largest removed pairs (exporter -> importer):")
    for r in by_pair[by_pair["land"]].nlargest(12, "tonnes").itertuples():
        rules = ", ".join(rule for rule in RULES if getattr(r, rule))
        print(f"    {r.iso3_o} -> {r.iso3_d}: {r.tonnes / 1e6:6.1f} Mt, "
              f"{r.value_usd / 1e9:6.1f} bn USD  ({rules})")


def print_classes(trade: pd.DataFrame, demand: pd.DataFrame) -> None:
    """World and kept tonnes and value per class."""
    world = trade.groupby("class")[["tonnes", "usd"]].sum()
    kept = demand.groupby("class")[["tonnes", "value_usd"]].sum()
    table = pd.DataFrame({
        "world_bn_t": world["tonnes"] / 1e9, "kept_bn_t": kept["tonnes"] / 1e9,
        "kept_%_of_class_t": 100 * kept["tonnes"] / world["tonnes"],
        "kept_tn_usd": kept["value_usd"] / 1e12,
        "kept_usd_per_t": kept["value_usd"] / kept["tonnes"],
        "share_of_kept_t_%": 100 * kept["tonnes"] / kept["tonnes"].sum()})
    print("\nBy commodity class (world = all BACI flows of seaborne products):")
    print(table.round(2).to_string())


def print_summary(trade: pd.DataFrame, dropped: pd.DataFrame, median: pd.Series,
                  pairs: pd.DataFrame, shared: pd.DataFrame, demand: pd.DataFrame) -> None:
    """Demand summary of SPEC §3.1 / §3.6."""
    world_t = trade["tonnes"].sum() + dropped["tonnes"].sum()
    world_v = trade["usd"].sum() + dropped["usd"].sum()
    print("=" * 70)
    print("DEMAND SUMMARY (SPEC 3.1, 3.6)")
    print("=" * 70)
    print(f"World trade (BACI, all flows, imputed q included): {world_t / 1e9:.2f} billion t, "
          f"{world_v / 1e12:.2f} trillion USD, {len(trade) + len(dropped):,} flows")
    print_imputation(pd.concat([trade, dropped]), median)
    print(f"\nNot seaborne, dropped (config not_seaborne {sorted(dropped['k'].str[:4].unique())}): "
          f"{dropped['tonnes'].sum() / 1e6:.1f} Mt ({pct(dropped['tonnes'].sum(), world_t)}), "
          f"{dropped['usd'].sum() / 1e9:.1f} bn USD ({pct(dropped['usd'].sum(), world_v)}); "
          f"{pct(dropped['imputed'].sum(), len(dropped))} of these flows had imputed q")
    print_land_rules(pairs, world_t, world_v)

    intra = shared[shared["o"] == shared["d"]]
    print(f"\nIntra-region trade dropped (after land rules): {pct(intra['tonnes'].sum(), world_t)} of "
          f"world tonnes, {pct(intra['value_usd'].sum(), world_v)} of value")
    print(f"\nKEPT IN THE MODEL: {demand['tonnes'].sum() / 1e9:.2f} billion t = "
          f"{pct(demand['tonnes'].sum(), world_t)} of world tonnes;  "
          f"{demand['value_usd'].sum() / 1e12:.2f} trillion USD = {pct(demand['value_usd'].sum(), world_v)} of value")
    kept_imputed = shared.loc[shared["o"] != shared["d"], "tonnes_imputed"].sum()
    print(f"  of the kept tonnes, imputed: {pct(kept_imputed, demand['tonnes'].sum())}")
    totals = pair_totals(demand)
    print(f"Region pairs with demand: {len(totals)} of 756; (pair, class) rows: {len(demand)}")
    print_classes(trade, demand)

    print("\nTop 10 region pairs by tonnes (all classes):")
    print(totals.nlargest(10, "Mt").round(1).to_string(index=False))
    print("\nTop 10 region pairs by value (all classes):")
    print(totals.nlargest(10, "bn_usd").round(1).to_string(index=False))
    for name, group in demand.groupby("class"):
        top = pair_totals(group).nlargest(5, "Mt")
        print(f"\nTop 5 pairs, {name}: " + "; ".join(
            f"{r.o}->{r.d} {r.Mt:.0f} Mt ({r.usd_per_t:,.0f} USD/t)" for r in top.itertuples()))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = load_yaml("config.yaml")
    processed = PROJECT_ROOT / config["paths"]["processed_dir"]

    trade, codes = read_baci(config)
    trade, median = impute_missing_tonnes(trade)
    trade = add_classes(trade, config["commodity_classes"])
    not_cargo = is_not_seaborne(trade, config.get("not_seaborne") or [])
    dropped, trade = trade[not_cargo], trade[~not_cargo]

    pairs = flag_land_pairs(country_pairs(trade, codes),
                            pd.read_csv(processed / "contig_pairs.csv"), config["land_pairs"])
    shared = to_region_pairs(pairs[~pairs["land"]],
                             pd.read_csv(processed / "country_to_region.csv"))
    demand = demand_table(shared)

    if abs(shared["tonnes"].sum() - pairs.loc[~pairs["land"], "tonnes"].sum()) > 1e-6 * pairs["tonnes"].sum():
        raise RuntimeError("Tonnes were lost or created when sharing countries out to regions")
    demand.round({"tonnes": 1, "value_usd": 0, "value_per_tonne_usd": 2}).to_csv(
        processed / "demand.csv", index=False)
    print_summary(trade, dropped, median, pairs, shared, demand)
    print(f"\nWrote {len(demand)} rows to {processed / 'demand.csv'}")


if __name__ == "__main__":
    main()
