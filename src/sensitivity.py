"""
Phase 4.8: sensitivity analysis (SPEC.md §4.8).

Question: does the ranking of the chokepoints by closure value (SPEC §4.3) change
when an uncertain parameter changes?

For every run ("variant") we change ONE thing, then redo everything the results
depend on:
    1. the baseline calibration (scale factor s and Panama friction f, SPEC §3.4, §3.7),
    2. the baseline solution,
    3. the 7 closures (one capacitated chokepoint at capacity 0 at a time).
We compare the variant's closure values with the base run's by the Spearman
rank correlation rho:
    rho = Pearson correlation of the two lists of RANKS (1 = most valuable).
rho = 1 means the same order; rho = -1 the reverse order. With 7 chokepoints,
one swap of two neighbours gives rho = 1 - 6 x 2 / (7 x 48) = 0.964.

Variants (factor = config sensitivity.factor = 0.5, i.e. x0.5 and x1.5):
    shipping cost, all classes            x0.5 / x1.5
    shipping cost, one class at a time    low / high end of the documented range, and x0.5 / x1.5
    holding rate                          x0.5 / x1.5
    lost-trade factor                     0.25 / 0.75 / 1.0 (base 0.5)
    capacity percentile                   99 x 0.5 = 49.5 / 99 x 1.5, capped at 100
    Panama eligible share, one class      x0.5 / x1.5 (capped at 1)
    pipeline tariff                       x0.5 / x1.5
    pipeline capacity                     x0.5 (stands for spare instead of total capacity) / 0 (no pipelines)
    dry-bulk refinement list              without
    electricity (HS 2716)                 included
    Europe-US trade off the US West Coast moved to US_E / US_G,
        once with f re-fitted and once with f kept at the base value.
Every run also records each chokepoint's substitutability index (net lost trade / change in
social cost), its class (non-substitutable if the index > 0.5; SPEC §4.3), whether it is
borderline (index 0.45 to 0.55), whether the index had to be clipped to [0, 1] (a part is negative:
the closure frees room on a row that binds at baseline), and the class of the Checkpoint 4b log rule
as a robustness note.

Run from the project folder:   python src/sensitivity.py
"""

import copy
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import demand as demand_module
import model
import scenarios

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES = PROJECT_ROOT / "outputs" / "tables"


# ---------------------------------------------------------------------------
# Building the variants
# ---------------------------------------------------------------------------
def changed(config: dict, path: list, value) -> dict:
    """A deep copy of config with config[path[0]][path[1]]... set to value."""
    new = copy.deepcopy(config)
    node = new
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return new


def variant(name: str, parameter: str, setting: str, config: dict, demand: str = "file",
            friction: float = None) -> dict:
    """One run. demand: 'file' = demand.csv, 'rebuild' = from BACI with this config, 'europe_us'."""
    return {"variant": name, "parameter": parameter, "setting": setting, "config": config,
            "demand": demand, "friction": friction}


def multiplier_variants(config: dict) -> list:
    """The x(1 - factor) and x(1 + factor) runs of SPEC §4.8."""
    costs, f = config["costs"], config["sensitivity"]["factor"]
    runs = []
    for mult in (1 - f, 1 + f):
        tag = f"x{mult:g}"
        rates = {g: v * mult for g, v in costs["shipping_cost_per_tonne_nm"].items()}
        runs.append(variant(f"shipping cost {tag}", "shipping_cost_per_tonne_nm (all classes)", tag,
                            changed(config, ["costs", "shipping_cost_per_tonne_nm"], rates)))
        runs.append(variant(f"holding rate {tag}", "holding_rate_per_day", tag,
                            changed(config, ["costs", "holding_rate_per_day"], costs["holding_rate_per_day"] * mult)))
        tariff = config["pipelines"]["tariff_usd_per_t"] * mult
        runs.append(variant(f"pipeline tariff {tag}", "pipelines.tariff_usd_per_t", f"{tariff:g}",
                            changed(config, ["pipelines", "tariff_usd_per_t"], tariff)))
        percentile = min(config["capacity"]["percentile"] * mult, config["sensitivity"]["percentile_cap"])
        runs.append(variant(f"capacity percentile {percentile:g}", "capacity percentile", f"{percentile:g}",
                            changed(config, ["capacity", "percentile"], percentile)))
    for factor in config["sensitivity"]["lost_trade_factors"]:
        runs.append(variant(f"lost-trade factor {factor:g}", "lost_trade_factor", f"{factor:g}",
                            changed(config, ["costs", "lost_trade_factor"], factor)))
    pipes = config["pipelines"]["capacity_million_bpd"]
    for mult, name in ((1 - f, f"pipeline capacity x{1 - f:g}"), (0.0, "no pipelines (capacity 0)")):
        runs.append(variant(name, "pipelines.capacity_million_bpd", f"x{mult:g}",
                            changed(config, ["pipelines", "capacity_million_bpd"], {g: v * mult for g, v in pipes.items()})))
    return runs


def class_variants(config: dict) -> list:
    """
    Per class: shipping cost at the low / high end of its sourced range, and at x0.5 / x1.5 of its
    central value (SPEC §4.8, human decision after the Checkpoint 4b follow-ups); Panama share x0.5 / x1.5.
    """
    costs, f = config["costs"], config["sensitivity"]["factor"]
    runs = []
    for g in model.CLASSES:
        central = costs["shipping_cost_per_tonne_nm"][g]
        settings = list(zip(("low", "high"), costs["shipping_cost_range_per_tonne_nm"][g]))
        settings += [(f"x{mult:g}", central * mult) for mult in (1 - f, 1 + f)]
        for end, value in settings:
            runs.append(variant(f"shipping cost {g} {end}", f"shipping_cost_per_tonne_nm.{g}", f"{value:g}",
                                changed(config, ["costs", "shipping_cost_per_tonne_nm", g], value)))
    for g in model.CLASSES:
        for mult in (1 - f, 1 + f):
            share = min(costs["panama_eligible_share"][g] * mult, 1.0)
            runs.append(variant(f"Panama share {g} x{mult:g}", f"panama_eligible_share.{g}", f"{share:g}",
                                changed(config, ["costs", "panama_eligible_share", g], share)))
    return runs


def demand_variants(config: dict, base_friction: float) -> list:
    """Runs whose demand table changes: refinements, electricity, Europe-US."""
    refinements = set(config["sensitivity"]["dry_bulk_refinements"])
    dry = config["commodity_classes"]["dry_bulk"]
    if not refinements <= set(dry):
        raise RuntimeError(f"Refinements not in commodity_classes.dry_bulk: {sorted(refinements - set(dry))}")
    return [
        variant("without dry-bulk refinements", "commodity_classes.dry_bulk", "HS 25-26, 2701-2704, 10-12, 31 only",
                changed(config, ["commodity_classes", "dry_bulk"], [c for c in dry if c not in refinements]),
                demand="rebuild"),
        variant("electricity included", "not_seaborne", "[] (HS 2716 kept as liquid bulk)",
                changed(config, ["not_seaborne"], []), demand="rebuild"),
        variant("Europe-US via US_E/US_G (f re-fitted)", "Europe-US region assignment", "US_W share moved",
                config, demand="europe_us"),
        variant("Europe-US via US_E/US_G (f fixed)", "Europe-US region assignment",
                f"US_W share moved, f = {base_friction:.2f}", config, demand="europe_us", friction=base_friction),
    ]


# ---------------------------------------------------------------------------
# Europe-US reassignment
# ---------------------------------------------------------------------------
def reassign_europe_us(countries: pd.DataFrame, mapping: pd.DataFrame, rule: dict) -> tuple:
    """
    Move the USA's West Coast share of its trade with Europe to the East and Gulf coasts.
      US exports to Europe that leave from US_W are shared out to US_E and US_G in
      proportion to the USA's EXPORT weights of those two regions;
      US imports from Europe that arrive in US_W, in proportion to its IMPORT weights.
    Tonnes and value move together. Returns (new country table, tonnes moved).
    """
    usa = mapping[mapping["iso3"] == rule["country"]].set_index("region")
    europe = countries["o"].isin(rule["europe"]), countries["d"].isin(rule["europe"])
    sides = [("o", "iso3_o", "weight_export", europe[1]), ("d", "iso3_d", "weight_import", europe[0])]
    moved_mask = pd.Series(False, index=countries.index)
    pieces = []
    for region_col, iso_col, weight_col, partner_in_europe in sides:
        hit = (countries[iso_col] == rule["country"]) & (countries[region_col] == rule["from_region"]) & partner_in_europe
        weights = usa.loc[rule["to_regions"], weight_col]
        for region, share in (weights / weights.sum()).items():
            rows = countries[hit]
            pieces.append(rows.assign(**{region_col: region, "tonnes": rows["tonnes"] * share,
                                         "value_usd": rows["value_usd"] * share}))
        moved_mask |= hit
    new = pd.concat([countries[~moved_mask]] + pieces, ignore_index=True)
    return new, float(countries.loc[moved_mask, "tonnes"].sum())


# ---------------------------------------------------------------------------
# One run
# ---------------------------------------------------------------------------
def closure_values(network, capacity, config: dict) -> tuple:
    """Baseline solution and the closure table (Delta total cost, parts, classification) of each chokepoint."""
    base = model.solve(network, capacity)
    base_money = scenarios.money(network, base)
    groups = {c: [c] for c in config["chokepoints"]["capacitated"]}
    table, _ = scenarios.closures(network, capacity, base, base_money, groups, config)
    return base, base_money, table.set_index("scenario")


def describe(base, base_money, calibration, closures: pd.DataFrame) -> dict:
    """The numbers recorded for every run."""
    binding = base.shadow_price[base.shadow_price > 1e-6]
    size = base.panama_size_price[base.panama_size_price > 1e-6]
    values = closures["d_total_bn"]
    ranking = values.sort_values(ascending=False)
    pipes = base.flows[base.flows.index.str.startswith(model.pipelines.PREFIX)]
    return {"s": calibration["s"], "friction_usd_per_t": calibration["friction"],
            "panama_flow_Mt": base.flows.get("panama", 0.0) / 1e6,
            "base_total_bn": base_money["total"] / 1e9, "base_real_bn": base_money["real"] / 1e9,
            "base_unserved_Mt": base_money["unserved_t"] / 1e6,
            "pipeline_flow_Mt": ";".join(f"{g.replace(model.pipelines.PREFIX, '')}:{v / 1e6:.1f}"
                                         for g, v in pipes.items()),
            "binding_capacity": ";".join(f"{c}:{p:.2f}" for c, p in binding.items()),
            "n_size_rows_binding": len(size),
            "size_price_median": float(size.median()) if len(size) else 0.0,
            **{f"closure_{c}_bn": v for c, v in values.items()},
            **{f"index_{c}": closures.loc[c, "substitutability_index"] for c in values.index},
            **{f"class_{c}": closures.loc[c, "classification"] for c in values.index},
            **{f"borderline_{c}": closures.loc[c, "borderline"] for c in values.index},
            **{f"clipped_{c}": closures.loc[c, "index_clipped"] for c in values.index},
            **{f"class_log_{c}":closures.loc[c, "classification_log_rule"] for c in values.index},
            "ranking": " > ".join(scenarios.label_of({}, c) for c in ranking.index)}


def run(spec: dict, prepared: dict, base_countries: pd.DataFrame, mapping: pd.DataFrame) -> dict:
    """Build the run's demand, re-calibrate, solve the baseline and the closures."""
    config, demand, moved = spec["config"], None, np.nan
    if spec["demand"] == "rebuild":
        demand = demand_module.build_demand(prepared, config)["demand"]
    elif spec["demand"] == "europe_us":
        countries, moved = reassign_europe_us(base_countries, mapping, config["sensitivity"]["europe_us"])
        demand = demand_module.demand_table(countries)
    start = time.perf_counter()
    network, capacity, _, calibration = model.baseline(config, demand=demand, friction=spec["friction"])
    base, base_money, closures = closure_values(network, capacity, config)
    row = {key: spec[key] for key in ("variant", "parameter", "setting")}
    row.update(describe(base, base_money, calibration, closures))
    row["moved_Mt_unscaled"] = moved / 1e6
    row["seconds"] = time.perf_counter() - start
    return row


def compare(table: pd.DataFrame, chokepoints: list) -> pd.DataFrame:
    """Spearman rho of every run's closure values against the base run's, and 'same order?'."""
    columns = [f"closure_{c}_bn" for c in chokepoints]
    base = table.iloc[0][columns].astype(float)
    table["spearman_rho"] = [spearmanr(base, row[columns].astype(float))[0] for _, row in table.iterrows()]
    table["same_ranking"] = table["ranking"] == table.iloc[0]["ranking"]
    return table


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def print_report(table: pd.DataFrame) -> None:
    """Checkpoint 4 / §4.8 summary."""
    print("=" * 70)
    print("4.8 SENSITIVITY - closure ranking under changed parameters")
    print("=" * 70)
    short = table[["variant", "s", "friction_usd_per_t", "base_total_bn", "closure_ormuz_bn",
                   "closure_panama_bn", "spearman_rho", "same_ranking"]]
    print(short.round(3).to_string(index=False))
    print(f"\nBase ranking: {table.iloc[0]['ranking']}")
    changed_rows = table[~table["same_ranking"]]
    print(f"Runs with a different ranking: {len(changed_rows)} of {len(table) - 1}; "
          f"lowest rho = {table['spearman_rho'].min():.3f}")
    for r in changed_rows.itertuples():
        print(f"    {r.variant:42s} rho {r.spearman_rho:.3f}: {r.ranking}")
    chokepoints = [c.replace("index_", "") for c in table.columns if c.startswith("index_")]
    print("\nSubstitutability index of each closure (net lost trade / change in social cost) and class "
          "(S = substitutable, N = non-substitutable: index > 0.5; * = borderline, index 0.45 to 0.55):")
    view = table[["variant"]].copy()
    for c in chokepoints:
        view[c] = [f"{'S' if k == 'substitutable' else 'N'} {100 * share:3.0f}%{'*' if flag else ' '}"
                   for k, share, flag in zip(table[f"class_{c}"], table[f"index_{c}"], table[f"borderline_{c}"])]
    print(view.to_string(index=False))
    flagged = [(r["variant"], c) for _, r in table.iterrows() for c in chokepoints if r[f"borderline_{c}"]]
    print(f"Borderline closures: {len(flagged)} of {len(table) * len(chokepoints)}"
          + (": " + "; ".join(f"{v} / {c}" for v, c in flagged) if flagged else ""))
    clipped = [(r["variant"], c) for _, r in table.iterrows() for c in chokepoints if r[f"clipped_{c}"]]
    print(f"Index clipped to [0, 1] (a part is negative: the closure frees room on a row that binds at baseline): "
          f"{len(clipped)} of {len(table) * len(chokepoints)}"
          + (": " + "; ".join(f"{v} / {c}" for v, c in clipped) if clipped else ""))
    differ = [(r["variant"], c) for _, r in table.iterrows() for c in chokepoints
              if r[f"class_{c}"] != r[f"class_log_{c}"]]
    print(f"Robustness note - the Checkpoint 4b log rule gives a different class in {len(differ)} of "
          f"{len(table) * len(chokepoints)} closures" + (": " + "; ".join(f"{v} / {c}" for v, c in differ)
                                                       if differ else ""))
    print("\nPanama and pipeline details (baseline flows, binding rows, Panama closure value):")
    cols = ["variant", "friction_usd_per_t", "panama_flow_Mt", "pipeline_flow_Mt", "binding_capacity",
            "n_size_rows_binding", "size_price_median", "closure_panama_bn", "moved_Mt_unscaled"]
    print(table[cols].round(2).to_string(index=False))


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = model.load_yaml("config.yaml")
    started = time.perf_counter()
    base_spec = variant("base", "-", "as in config.yaml", config)
    base_row = run(base_spec, None, None, None)
    print(f"Base run: s = {base_row['s']:.4f}, f = {base_row['friction_usd_per_t']:.2f} USD/t "
          f"({base_row['seconds']:.0f} s)")
    prepared = demand_module.prepared_trade(config)
    base_countries = demand_module.build_demand(prepared, config)["countries"]
    mapping = model.read_processed(config, "country_to_region.csv", keep_default_na=False)
    specs = multiplier_variants(config) + class_variants(config) + demand_variants(config, base_row["friction_usd_per_t"])
    rows = [base_row]
    for spec in specs:
        rows.append(run(spec, prepared, base_countries, mapping))
        print(f"  {spec['variant']:45s} s = {rows[-1]['s']:.4f}  f = {rows[-1]['friction_usd_per_t']:6.2f}  "
              f"({rows[-1]['seconds']:.0f} s)")
    chokepoints = config["chokepoints"]["capacitated"]
    table = compare(pd.DataFrame(rows), chokepoints)
    table.to_csv(TABLES / "sensitivity.csv", index=False)
    print_report(table)
    print(f"\nWrote {TABLES / 'sensitivity.csv'} ({time.perf_counter() - started:.0f} s in all)")


if __name__ == "__main__":
    main()
