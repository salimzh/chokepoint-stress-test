"""
Demand: how many tonnes (and dollars) of goods travel by sea between each
pair of regions in one year, by commodity class (SPEC.md §3.1 and §3.6).

Steps
-----
1. BACI 2024 trade flows: exporter i, importer j, product k,
   value v (thousand USD), quantity q (tonnes).
1b. Quantity outliers (config.yaml -> quantity_cleaning). A few big flows report
   far too many tonnes for their value. Each flow with q >= min_tonnes is
   compared with a reference price: the tonne-weighted MEDIAN unit value
   (USD per tonne) of all OTHER flows of the same HS6 product. If its own unit
   value is below low_ratio x reference, its tonnes are recomputed:
       q = value / reference.
   Example: UAE -> Thailand crude oil 2024 reports 151.7 Mt for 14.75 bn USD,
   i.e. 97 USD/t; the other crude flows' median is 580 USD/t; 97 < 0.2 x 580,
   so q becomes 14.75 bn / 580 = 25.4 Mt.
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
3b. Energy flag for reporting (config.yaml -> energy_reporting): all HS 27
   (oil, gas, coal, petroleum coke), whatever the physical class. Coal is
   carried like dry bulk but counts as energy in the reports.
3c. Crude flag (config.yaml -> crude_oil): HS 2709, crude oil. Only crude oil
   may use the bypass pipelines (SPEC §3.8).
4. Add up all products: one row per (exporter a, importer b, class g, energy e, crude).
5. Land rules (config.yaml -> land_pairs). Drop a country pair if
     - the two countries share a land border (CEPII Gravity contig = 1), or
     - both are in the EU, or
     - both are in the Eurasian Economic Union (EAEU), or
     - both are in continental Europe (the EU members plus Moldova, Belarus,
       the Western Balkans and Switzerland), or
     - one is a Central Asian country and the other is China or Russia (Phase 4c).
   Trade of these pairs goes mostly by road, rail or pipeline.
   A few neighbours trade port-to-port by sea (land_pairs.sea_exceptions,
   e.g. India - China across the Himalayas); they are kept.
6. Countries -> regions, with the weights of country_to_region.csv. The
   exporter's trade leaves from its regions with EXPORT weights we, the
   importer's arrives in its regions with IMPORT weights wi:
       tonnes(r, s, g) = sum over country pairs (a, b) of  tonnes(a, b, g) x we(a, r) x wi(b, s)
   Most countries have one region with weight 1; split countries have several
   regions whose weights add up to 1, so no tonne is lost or created.
6b. Phase 4c: Kazakhstan, Uzbekistan, Kyrgyzstan, Tajikistan, Turkmenistan and
   Armenia get their own inland node (INL_KAZ, ...; config central_asia.inland_nodes)
   instead of the Black Sea region. They reach the sea through land gateways (gateways.py).
7. Drop pairs inside one region (r = s): no long sea voyage, no chokepoint.
   Also drop pairs between two inland nodes (e.g. INL_KAZ -> INL_TJK): they have no
   sea leg; before Phase 4c both were in BLACK, so this trade was already left out.
8. Write data/processed/demand.csv:
       o, d, class, energy, crude, tonnes, value_usd, value_per_tonne_usd
   and data/processed/demand_countries.csv (the same, before summing over
   countries: which exporter and importer each region-pair tonne comes from;
   used to share cost changes out to countries in Phase 4.6).

Run from the project folder:   python src/demand.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from download_baci import baci_url, read_country_codes, read_trade

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RULES = {"contiguous": "land border (Gravity contig = 1)",
         "intra_eu": "both in the EU",
         "intra_eaeu": "both in the EAEU",
         "continental_europe": "both in continental Europe",
         "central_asia_land": "Central Asia with China or Russia"}
KEYS = ["class", "energy", "crude"]  # what one demand row is split by, besides its countries or regions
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
# Step 1b: quantity outliers
# ---------------------------------------------------------------------------
def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    """
    The value in the middle of the WEIGHT: sort the values, add up their weights,
    and return the first value where the running total reaches half of all weight.
    Here: the price (USD/t) paid for the "middle tonne" of a product.
    """
    order = np.argsort(values)
    running = np.cumsum(weights[order])
    return float(values[order][np.searchsorted(running, running[-1] / 2)])


def reference_prices(trade: pd.DataFrame, min_tonnes: float) -> pd.Series:
    """
    For every flow with reported q >= min_tonnes: the tonne-weighted median unit value
    (USD/t) of all OTHER flows of its HS6 product with a reported q. Leaving the flow
    itself out stops one huge wrong flow from setting its own reference.
    """
    known = trade[trade["q"].notna() & (trade["q"] > 0)]
    big = known[known["q"] >= min_tonnes]
    pool = known[known["k"].isin(big["k"].unique())]
    reference = {}
    for _, product in pool.groupby("k"):
        unit_value = (product["v"] * 1000 / product["q"]).to_numpy()
        tonnes = product["q"].to_numpy()
        for position in np.flatnonzero(tonnes >= min_tonnes):
            others = np.arange(len(product)) != position
            if others.any():
                reference[product.index[position]] = weighted_median(unit_value[others], tonnes[others])
    return pd.Series(reference, dtype=float)


def clean_quantity_outliers(trade: pd.DataFrame, rule: dict) -> tuple:
    """
    Recompute q = value / reference for big flows priced below low_ratio x reference.
    Returns (trade with q fixed and a True/False column `cleaned`, table of the fixed flows).
    Only too-LOW prices (too many tonnes) are fixed: a too-high price in a mixed HS6 code
    is usually a real, valuable good (e.g. lithium concentrate in 253090).
    """
    reference = reference_prices(trade, rule["min_tonnes"])
    checked = trade.loc[reference.index]
    unit_value = checked["v"] * 1000 / checked["q"]
    low = unit_value < rule["low_ratio"] * reference
    fixed = pd.DataFrame({"i": checked["i"], "j": checked["j"], "k": checked["k"],
                          "value_usd": checked["v"] * 1000, "q_reported": checked["q"],
                          "usd_per_t": unit_value, "reference_usd_per_t": reference})[low]
    fixed["q_cleaned"] = fixed["value_usd"] / fixed["reference_usd_per_t"]
    cleaned = trade.assign(cleaned=False)
    cleaned.loc[fixed.index, "q"] = fixed["q_cleaned"]
    cleaned.loc[fixed.index, "cleaned"] = True
    return cleaned, fixed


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


def add_flag(trade: pd.DataFrame, prefixes: list, column: str) -> pd.DataFrame:
    """Column `column`: True for products whose code starts with one of the prefixes (e.g. energy = HS 27)."""
    hit = pd.Series(False, index=trade.index)
    for prefix in prefixes:
        hit |= trade["k"].str.startswith(prefix)
    return trade.assign(**{column: hit})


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
    """Sum all products: one row per (exporter, importer, class, energy, crude) with ISO3 codes."""
    trade = trade.assign(tonnes_imputed=trade["tonnes"].where(trade["imputed"], 0.0))
    pairs = (trade.groupby(["i", "j"] + KEYS)[["usd", "tonnes", "tonnes_imputed"]].sum()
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
    europe = set(land["eu"]) | set(land.get("continental_europe") or [])
    kept = {(a, b) for a, b in exceptions} | {(b, a) for a, b in exceptions}
    flagged = pairs.assign(
        sea_exception=[(a, b) in kept for a, b in zip(pairs["iso3_o"], pairs["iso3_d"])],
        contiguous=[(a, b) in borders for a, b in zip(pairs["iso3_o"], pairs["iso3_d"])],
        intra_eu=pairs["iso3_o"].isin(land["eu"]) & pairs["iso3_d"].isin(land["eu"]),
        intra_eaeu=pairs["iso3_o"].isin(land["eaeu"]) & pairs["iso3_d"].isin(land["eaeu"]),
        continental_europe=pairs["iso3_o"].isin(europe) & pairs["iso3_d"].isin(europe),
        central_asia_land=central_asia_land(pairs, land))
    if not land["contiguous"]:
        flagged["contiguous"] = False
    flagged["land"] = flagged[list(RULES)].any(axis=1)
    return flagged


def central_asia_land(pairs: pd.DataFrame, land: dict) -> pd.Series:
    """
    Phase 4c (gateways doc §2.1): trade of the Central Asian countries with China and Russia is land
    trade (rail, pipelines), also where they share no border (e.g. Turkmenistan -> China pipeline gas).
    """
    rule = land.get("central_asia") or {}
    countries, partners = set(rule.get("countries") or []), set(rule.get("partners") or [])
    a, b = pairs["iso3_o"], pairs["iso3_d"]
    return (a.isin(countries) & b.isin(partners)) | (a.isin(partners) & b.isin(countries))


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


def with_inland_nodes(mapping: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Phase 4c: each Central Asian country (and Armenia) gets its own inland node, weight 1, instead of BLACK."""
    nodes = (config.get("central_asia") or {}).get("inland_nodes") or {}
    if not nodes:
        return mapping
    inland = pd.DataFrame({"iso3": list(nodes), "region": list(nodes.values()), "weight_export": 1.0,
                           "weight_import": 1.0, "landlocked": True, "note": "Phase 4c inland node"})
    return pd.concat([mapping[~mapping["iso3"].isin(nodes)], inland], ignore_index=True)


def kept_rows(shared: pd.DataFrame, config: dict) -> pd.Series:
    """True for region pairs kept in the model: different regions, and not two inland nodes."""
    nodes = set(((config.get("central_asia") or {}).get("inland_nodes") or {}).values())
    return (shared["o"] != shared["d"]) & ~(shared["o"].isin(nodes) & shared["d"].isin(nodes))


def demand_table(shared: pd.DataFrame) -> pd.DataFrame:
    """Sum over country pairs: one row per (o, d, class, energy, crude), o != d."""
    between = shared[shared["o"] != shared["d"]]
    demand = between.groupby(["o", "d"] + KEYS)[["tonnes", "value_usd"]].sum().reset_index()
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


def print_cleaning(fixed: pd.DataFrame, codes: pd.DataFrame, pairs: pd.DataFrame, rule: dict) -> None:
    """The flows whose quantity was recomputed, and whether the land rules drop them anyway."""
    iso3 = codes.set_index("country_code")["country_iso3"]
    table = fixed.assign(exporter=fixed["i"].map(iso3), importer=fixed["j"].map(iso3))
    land = pairs.groupby(["iso3_o", "iso3_d"])["land"].any()
    table["land_pair"] = [land.get((a, b), False) for a, b in zip(table["exporter"], table["importer"])]
    print(f"\nQuantity outliers (q >= {rule['min_tonnes'] / 1e6:g} Mt, price < {rule['low_ratio']} x the "
          f"tonne-weighted HS6 median of the other flows): {len(table)} flows, "
          f"{table['q_reported'].sum() / 1e6:,.1f} Mt reported -> {table['q_cleaned'].sum() / 1e6:,.1f} Mt; "
          f"in sea pairs (not removed by the land rules): "
          f"{table.loc[~table['land_pair'], 'q_reported'].sum() / 1e6:,.1f} -> "
          f"{table.loc[~table['land_pair'], 'q_cleaned'].sum() / 1e6:,.1f} Mt")
    show = table.sort_values("q_reported", ascending=False)
    for r in show.itertuples():
        print(f"    {r.exporter}->{r.importer} HS {r.k}: {r.value_usd / 1e9:6.2f} bn USD, "
              f"{r.q_reported / 1e6:7.2f} Mt ({r.usd_per_t:8.2f} USD/t; reference {r.reference_usd_per_t:8.2f}) "
              f"-> {r.q_cleaned / 1e6:6.2f} Mt" + ("   [land pair, dropped anyway]" if r.land_pair else ""))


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
    inland = shared[(shared["o"] != shared["d"]) & ~shared["kept"]]
    print(f"Trade between two inland nodes dropped (Phase 4c): {inland['tonnes'].sum() / 1e6:.2f} Mt, "
          f"{inland['value_usd'].sum() / 1e9:.2f} bn USD")
    print(f"\nKEPT IN THE MODEL: {demand['tonnes'].sum() / 1e9:.2f} billion t = "
          f"{pct(demand['tonnes'].sum(), world_t)} of world tonnes;  "
          f"{demand['value_usd'].sum() / 1e12:.2f} trillion USD = {pct(demand['value_usd'].sum(), world_v)} of value")
    kept_imputed = shared.loc[shared["kept"], "tonnes_imputed"].sum()
    print(f"  of the kept tonnes, imputed: {pct(kept_imputed, demand['tonnes'].sum())}")
    totals = pair_totals(demand)
    print(f"Region pairs with demand: {len(totals)}; (pair, class) rows: {len(demand)}")
    print_classes(trade, demand)
    energy = demand[demand["energy"]]
    print(f"\nEnergy (HS 27 except electricity; reporting only): {energy['tonnes'].sum() / 1e9:.2f} billion t = "
          f"{pct(energy['tonnes'].sum(), demand['tonnes'].sum())} of kept tonnes; by class (Mt): "
          + str((energy.groupby("class")["tonnes"].sum() / 1e6).round(1).to_dict()))
    crude = demand[demand["crude"]]
    print(f"Crude oil (HS 2709; the only cargo allowed in the bypass pipelines): {crude['tonnes'].sum() / 1e9:.2f} "
          f"billion t = {pct(crude['tonnes'].sum(), demand['tonnes'].sum())} of kept tonnes; from GULF: "
          f"{crude.loc[crude['o'] == 'GULF', 'tonnes'].sum() / 1e6:,.1f} Mt")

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
def prepared_trade(config: dict) -> dict:
    """Steps 1-2: BACI flows with outlier quantities fixed and missing tonnes filled."""
    trade, codes = read_baci(config)
    trade, fixed = clean_quantity_outliers(trade, config["quantity_cleaning"])
    trade, median = impute_missing_tonnes(trade)
    return {"trade": trade, "codes": codes, "fixed": fixed, "median": median}


def build_demand(prepared: dict, config: dict) -> dict:
    """
    Steps 3-7 for one configuration (classes, energy and crude flags, not-seaborne list, land rules).
    Returns demand (o, d, class, energy, crude), the country-level table behind it, and the
    pieces the summary prints. The sensitivity runs call this with changed configs.
    """
    processed = PROJECT_ROOT / config["paths"]["processed_dir"]
    trade = add_classes(prepared["trade"], config["commodity_classes"])
    trade = add_flag(trade, config["energy_reporting"], "energy")
    trade = add_flag(trade, config["crude_oil"], "crude")
    not_cargo = is_not_seaborne(trade, config.get("not_seaborne") or [])
    dropped, trade = trade[not_cargo], trade[~not_cargo]
    pairs = flag_land_pairs(country_pairs(trade, prepared["codes"]),
                            pd.read_csv(processed / "contig_pairs.csv"), config["land_pairs"])
    mapping = with_inland_nodes(pd.read_csv(processed / "country_to_region.csv", keep_default_na=False), config)
    shared = to_region_pairs(pairs[~pairs["land"]], mapping)
    if abs(shared["tonnes"].sum() - pairs.loc[~pairs["land"], "tonnes"].sum()) > 1e-6 * pairs["tonnes"].sum():
        raise RuntimeError("Tonnes were lost or created when sharing countries out to regions")
    shared["kept"] = kept_rows(shared, config)
    countries = shared.loc[shared["kept"], ["o", "d"] + KEYS + ["iso3_o", "iso3_d", "tonnes", "value_usd"]]
    return {"demand": demand_table(shared[shared["kept"]]), "countries": countries, "trade": trade,
            "dropped": dropped, "pairs": pairs, "shared": shared}


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = load_yaml("config.yaml")
    processed = PROJECT_ROOT / config["paths"]["processed_dir"]
    prepared = prepared_trade(config)
    built = build_demand(prepared, config)
    demand, countries = built["demand"], built["countries"]
    demand.round({"tonnes": 1, "value_usd": 0, "value_per_tonne_usd": 2}).to_csv(
        processed / "demand.csv", index=False)
    countries.round({"tonnes": 1, "value_usd": 0}).to_csv(processed / "demand_countries.csv", index=False)
    print_summary(built["trade"], built["dropped"], prepared["median"], built["pairs"], built["shared"], demand)
    print_cleaning(prepared["fixed"], prepared["codes"], built["pairs"], config["quantity_cleaning"])
    print(f"\nWrote {len(demand)} rows to {processed / 'demand.csv'} and {len(countries):,} rows to "
          f"{processed / 'demand_countries.csv'}")


if __name__ == "__main__":
    main()
