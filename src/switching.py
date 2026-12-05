"""
Phase 4d: supplier switching for crude oil, HS 2709 only ("Model S"; SPEC.md §6d).

Model F (fixed demand, Phases 3-4c)
-----------------------------------
Every pair k = (exporter region i, importer region j, class) must ship its own baseline
tonnes d[k]. If Hormuz closes, a Japanese refinery that bought Gulf crude cannot buy
American crude instead: the Gulf crude is simply lost.

Model S (switching, this file)
------------------------------
For crude oil only, an importer region j needs D_j tonnes, from ANY exporter region i:

    S_i  = baseline crude exports of i        (supply; no spare capacity in the base case)
    D_j  = baseline crude imports of j        (demand)
    B_ij = baseline crude tonnes from i to j  (BACI bilateral pattern)
    (all three scaled by the same s as everything else)

The flow from i to j may use any of the existing routes of (i, j) (sea routes, bypass
pipelines, Central Asian gateways). It is split into two parts:

    b_ij  <= B_ij   the baseline relationship, no premium
    e_ij  >= 0      new or expanded relationships, which pay a switching premium delta per tonne

delta = 2024 average |Brent - Dubai| price spread (World Bank Pink Sheet) in USD/t
(config switching.delta_usd_per_t; src/download_pinksheet.py). It stands for the cost of
running a refinery on a crude grade it was not buying before. delta is taken from the source
and NOT tuned to the 2026 observations, so validation B stays out-of-sample.

The LP of Model S = the LP of Model F (model.py) with these changes, crude oil only:

    demand rows:   sum_i sum_r (b_ijr + e_ijr) + u_j = D_j            for every importer j
    supply rows:   sum_j sum_r (b_ijr + e_ijr) <= S_i x (1 + headroom)  for every exporter i
    B rows:        sum_r b_ijr <= B_ij                                  for every baseline pair
    ship size:     sum of (b + e) on Panama routes of (i, j) <= panama share x sum of (b + e) of (i, j)
                   (the same rule as Model F, but per pair and proportional to the pair's flow,
                   because the pair's tonnes are no longer fixed)
    + all chokepoint, pipeline and gateway capacity rows, unchanged.

    cost of b_ijr = c[i,j,r] (as in Model F);  cost of e_ijr = c[i,j,r] + delta
    penalty of u_j = tonne-weighted mean of the Model F penalties P[k] of j's baseline crude pairs
    value per tonne of a new pair (for the holding cost) = the exporter's average crude value per tonne

Every other class keeps Model F exactly. Model S uses Model F's s and Panama friction f.
Pairs i -> i do not exist (intra-region trade is not in the demand file, and there is no route).

What this script reports (outputs/tables/switching_*.csv)
---------------------------------------------------------
1. Baseline check: Model S's bilateral crude flows vs B_ij (the BACI pattern) - the deviation.
2. Validations A (Red Sea 2024) and B (2026 stages) with Model S and Model F side by side: does
   the Cape magnitude and the sign of the Southeast Asian straits improve?
3. Closures (SPEC §4.3, §4.5) with Model S and Model F.
4. Sensitivity: delta x 0 and x 2, supply + 5% (config switching).

Run from the project folder:   python src/switching.py
"""

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

import gateways
import model
import pipelines
import scenarios

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES = PROJECT_ROOT / "outputs" / "tables"
CRUDE_CLASS = "liquid_bulk"
ANY = "any"   # exporter column of an importer unit: it may buy from any exporter


# ---------------------------------------------------------------------------
# Building Model S from the calibrated Model F network
# ---------------------------------------------------------------------------
def crude_pairs(network: model.Network) -> pd.DataFrame:
    """The crude pairs of Model F (scaled tonnes): o, d, tonnes, value_usd, value_per_tonne_usd, penalty, ..."""
    crude = network.pairs[network.pairs["crude"].astype(bool)]
    if set(crude["class"]) != {CRUDE_CLASS}:
        raise RuntimeError("Crude oil pairs are expected to be liquid bulk only")
    if crude.duplicated(["o", "d"]).any():
        raise RuntimeError("More than one crude pair per (exporter, importer)")
    return crude


def weighted_mean(table: pd.DataFrame, column: str, by: str) -> pd.Series:
    """
    Tonne-weighted mean of `column` for each value of `by`. A group whose tonnes are all 0
    (demand.csv rounds tonnes to 0.1 t) gets the plain mean instead.
    """
    weighted = (table[column] * table["tonnes"]).groupby(table[by]).sum()
    tonnes = table.groupby(by)["tonnes"].sum()
    plain = table.groupby(by)[column].mean()
    return (weighted / tonnes.where(tonnes > 0)).fillna(plain)


def candidates(crude: pd.DataFrame) -> pd.DataFrame:
    """
    Every (exporter i, importer j) with i != j, as rows shaped like demand.csv:
    tonnes = B_ij (0 for a new pair); value per tonne = the pair's own, or for a new pair the
    exporter's average crude value per tonne (tonne-weighted).
    """
    own = crude.set_index(["o", "d"])
    exporter_value = weighted_mean(crude, "value_per_tonne_usd", "o")
    rows = []
    for i in sorted(crude["o"].unique()):
        for j in sorted(crude["d"].unique()):
            if i == j:
                continue
            seen = (i, j) in own.index
            rows.append({"o": i, "d": j, "class": CRUDE_CLASS, "energy": True, "crude": True,
                         "tonnes": own.loc[(i, j), "tonnes"] if seen else 0.0,
                         "value_usd": own.loc[(i, j), "value_usd"] if seen else 0.0,
                         "value_per_tonne_usd": own.loc[(i, j), "value_per_tonne_usd"] if seen else exporter_value[i]})
    return pd.DataFrame(rows)


def candidate_paths(table: pd.DataFrame, config: dict, friction: float) -> pd.DataFrame:
    """
    All routes of every candidate pair that has at least one route (sea routes, bypass pipelines,
    Central Asian gateways), with Model F's route costs (Panama friction included).
    Returns the paths with columns o, d, B (baseline tonnes of the pair) and the cost parts.
    """
    routes = model.read_processed(config, "routes.csv", keep_default_na=False)
    full = gateways.with_gateway_routes(pipelines.with_pipeline_routes(routes, config), config)
    have = set(zip(full["o"], full["d"]))
    usable = table[[(o, d) in have for o, d in zip(table["o"], table["d"])]].reset_index(drop=True)
    built = model.with_friction(model.build_network(usable, routes, config), friction)
    paths = built.paths.merge(built.pairs[["k", "tonnes"]].rename(columns={"tonnes": "B"}), on="k")
    return paths


def importer_units(crude: pd.DataFrame) -> pd.DataFrame:
    """One demand unit per crude importer j: D_j, value, and the tonne-weighted mean penalty."""
    grouped = crude.groupby("d")
    units = pd.DataFrame({"tonnes": grouped["tonnes"].sum(), "value_usd": grouped["value_usd"].sum(),
                          "value_per_tonne_usd": weighted_mean(crude, "value_per_tonne_usd", "d"),
                          "penalty": weighted_mean(crude, "penalty", "d"),
                          "cheapest_route_cost": weighted_mean(crude, "cheapest_route_cost", "d")})
    units = units.reset_index()
    return units.assign(o=ANY, **{"class": CRUDE_CLASS}, energy=True, crude=True, panama_share=np.nan)


def extra_rows(paths: pd.DataFrame, supply: pd.Series, headroom: float, share: float) -> tuple:
    """
    The extra "<=" rows of Model S over the paths (only crude paths have entries):
      supply_<i>:    all crude paths leaving exporter i                   <= S_i x (1 + headroom)
      b_<i>_<j>:     the b-copies of pair (i, j)                           <= B_ij
      panama_<i>_<j>: (1 - share) x Panama paths - share x other paths     <= 0   (ship size)
    """
    crude = paths["copy"] != ""
    rows, columns, values, limits, names = [], [], [], [], []

    def add_row(name, path_index, coefficients, limit):
        rows.extend([len(names)] * len(path_index))
        columns.extend(path_index)
        values.extend(coefficients)
        limits.append(limit)
        names.append(name)

    for i, group in paths[crude].groupby("o"):
        add_row(f"supply_{i}", group.index, np.ones(len(group)), supply[i] * (1 + headroom))
    b_paths = paths[paths["copy"] == "b"]
    for (i, j), group in b_paths.groupby(["o", "d"]):
        add_row(f"b_{i}_{j}", group.index, np.ones(len(group)), group["B"].iloc[0])
    for (i, j), group in paths[crude].groupby(["o", "d"]):
        through = np.array(["panama" in ps for ps in group["passages"]])
        if through.any():
            add_row(f"panama_{i}_{j}", group.index, np.where(through, 1 - share, -share), 0.0)
    matrix = sparse.csr_matrix((values, (rows, columns)), shape=(len(names), len(paths)))
    return matrix, np.array(limits), names


def model_s(network: model.Network, config: dict, delta: float, headroom: float = 0.0) -> model.Network:
    """
    Model S built from the calibrated (scaled, Panama friction) Model F network.
    Paths get two new columns: copy ("" = not crude, "b" = baseline relationship, "e" = new or
    expanded, pays delta) and switching (delta on e-copies, else 0).
    """
    crude = crude_pairs(network)
    others = network.pairs[~network.pairs["crude"].astype(bool)]
    units = importer_units(crude)
    pairs = pd.concat([others.drop(columns="k"), units], ignore_index=True)
    pairs["k"] = pairs.index
    new_k = pd.Series(range(len(others)), index=others["k"])
    unit_k = pd.Series(range(len(others), len(pairs)), index=units["d"].to_numpy())

    plain = network.paths[network.paths["k"].isin(others["k"])].copy()
    plain["k"] = plain["k"].map(new_k)
    plain = plain.assign(copy="", B=0.0)
    found = candidate_paths(candidates(crude), config, network.friction)
    found["k"] = found["d"].map(unit_k)
    b_copy = found[found["B"] > 0].assign(copy="b")
    e_copy = found.assign(copy="e")
    paths = pd.concat([plain, b_copy, e_copy], ignore_index=True)
    paths["switching"] = np.where(paths["copy"] == "e", delta, 0.0)
    paths["cost"] = model.total_cost(paths)
    paths = paths.sort_values(["k", "copy", "o", "route_id"]).reset_index(drop=True)

    supply = crude.groupby("o")["tonnes"].sum()
    share = config["costs"]["panama_eligible_share"][CRUDE_CLASS]
    extra = extra_rows(paths, supply, headroom, share)
    return replace(network, pairs=pairs, paths=paths, crosses=model.crossing_matrix(paths), extra=extra)


# ---------------------------------------------------------------------------
# 1. Baseline check
# ---------------------------------------------------------------------------
def bilateral(network_s: model.Network, solution: model.Solution) -> pd.DataFrame:
    """Model S crude flows per (exporter, importer): b, e and total, next to B_ij (Mt/yr)."""
    paths = network_s.paths.assign(x=solution.x)
    crude = paths[paths["copy"] != ""]
    flows = crude.pivot_table(index=["o", "d"], columns="copy", values="x", aggfunc="sum", fill_value=0.0)
    flows = flows.reindex(columns=["b", "e"], fill_value=0.0)
    baseline = crude.groupby(["o", "d"])["B"].max()
    table = pd.DataFrame({"B_Mt": baseline / 1e6, "b_Mt": flows["b"] / 1e6, "e_Mt": flows["e"] / 1e6})
    table["model_s_Mt"] = table["b_Mt"] + table["e_Mt"]
    table["deviation_Mt"] = table["model_s_Mt"] - table["B_Mt"]
    return table.reset_index().rename(columns={"o": "exporter", "d": "importer"})


def baseline_check(table: pd.DataFrame, network_f, base_f, network_s, base_s) -> dict:
    """
    How far Model S's baseline is from the BACI bilateral pattern:
      moved = half the sum of |Model S - B| over all pairs = crude tonnes that changed supplier.
    """
    total = table["B_Mt"].sum()
    moved = table["deviation_Mt"].abs().sum() / 2
    changed = table[table["deviation_Mt"].abs() > 0.01]
    return {"crude_Mt": total, "moved_Mt": moved, "moved_share": moved / total,
            "e_flow_Mt": table["e_Mt"].sum(), "pairs_changed": len(changed),
            "baseline_pairs": int((table["B_Mt"] > 0).sum()),
            "new_pairs_used": int(((table["B_Mt"] == 0) & (table["model_s_Mt"] > 0.01)).sum()),
            "crude_unserved_Mt": crude_unserved(network_s, base_s) / 1e6,
            "total_cost_F_bn": base_f.objective / 1e9, "total_cost_S_bn": base_s.objective / 1e9}


def crude_unserved(network: model.Network, solution: model.Solution) -> float:
    """Unserved crude tonnes (Model F: crude pairs; Model S: importer units)."""
    return float(solution.u[network.pairs["crude"].astype(bool).to_numpy()].sum())


def baseline_flows(base_f, base_s, config: dict) -> pd.DataFrame:
    """Baseline tonnes through every passage and group, Model F vs Model S (Mt/yr)."""
    f = scenarios.modeled_flows(base_f, config)["all"] / 1e6
    s = scenarios.modeled_flows(base_s, config)["all"] / 1e6
    table = pd.DataFrame({"model_F_Mt": f, "model_S_Mt": s.reindex(f.index)})
    table["change_pct"] = 100 * (table["model_S_Mt"] / table["model_F_Mt"] - 1)
    return table.rename_axis("passage").reset_index()


# ---------------------------------------------------------------------------
# 2. Validations A and B, Model S vs Model F
# ---------------------------------------------------------------------------
def windows(config: dict) -> list:
    """(name, window, listed caps, compared passages) of validation A and the stages of validation B."""
    spec = config["scenarios"]
    red = spec["validation_red_sea"]
    out = [("A: Red Sea 2024", red["window"], red["capped_at_observed"], red["compare"])]
    for stage in spec["validation_2026"]["stages"]:
        out.append((f"B: {stage['name']} 2026", stage["window"], stage["capped_at_observed"],
                    spec["validation_2026"]["compare"]))
    return out


def validations(models: dict, capacity: pd.Series, config: dict, passages: list, method: str = "relative"):
    """
    Run every validation window with every model. models = {name: (network, baseline solution)}.
    Returns (one row per window x passage with each model's change, one fit row per window x model).
    """
    references = scenarios.reference_levels(config)
    reference = references[config["scenarios"]["cap_reference"]]
    rows, fits = [], []
    for name, window, listed, compare in windows(config):
        now = scenarios.observed_level(config, *window)
        capped, _ = scenarios.caps_for_window(config, now, reference, listed)
        tables = {}
        for label, (network, base) in models.items():
            table, solution = scenarios.run_validation(network, capacity, base, references, config, now, capped,
                                                       passages, method)
            tables[label] = table.set_index("passage")
            fits.append({"validation": name, "model": label, "cap_method": method,
                         **scenarios.fit_summary(table, compare, list(references)),
                         "crude_unserved_Mt": crude_unserved(network, solution) / 1e6,
                         "unserved_Mt": solution.u.sum() / 1e6})
        first = next(iter(tables.values()))
        for passage in compare:
            row = {"validation": name, "passage": passage, "capped": bool(first.loc[passage, "capped_at_observed"]),
                   "observed_change_vs_pre_crisis_pct": first.loc[passage, "observed_change_vs_pre_crisis_pct"],
                   "observed_change_vs_jan_oct_2023_pct": first.loc[passage, "observed_change_vs_jan_oct_2023_pct"]}
            for label, table in tables.items():
                row[f"{label}_base_Mt"] = table.loc[passage, "modeled_base_Mt"]
                row[f"{label}_scenario_Mt"] = table.loc[passage, "modeled_scenario_Mt"]
                row[f"{label}_change_pct"] = table.loc[passage, "modeled_change_pct"]
                row[f"{label}_energy_change_pct"] = table.loc[passage, "modeled_energy_change_pct"]
            rows.append(row)
    return pd.DataFrame(rows), pd.DataFrame(fits)


# ---------------------------------------------------------------------------
# 3. Closures, Model S vs Model F
# ---------------------------------------------------------------------------
CLOSURE_COLUMNS = ["d_total_bn", "d_social_bn", "rerouting_bn", "net_lost_trade_bn", "substitutability_index",
                   "index_clipped", "classification", "borderline", "unserved_Mt"]


def closures(models: dict, capacity: pd.Series, config: dict) -> pd.DataFrame:
    """Every single closure (SPEC §4.3) and combined scenario (§4.5) with each model, side by side."""
    groups = {scenarios.label_of(config, c): [c] for c in config["chokepoints"]["capacitated"]}
    groups.update(config["scenarios"]["combined"])
    tables = []
    for label, (network, base) in models.items():
        base_money = scenarios.money(network, base)
        table, solved = scenarios.closures(network, capacity, base, base_money, groups, config)
        crude = {name: crude_unserved(network, s) / 1e6 for name, s in solved.items()}
        table = table.assign(crude_unserved_Mt=table["scenario"].map(crude))
        tables.append(table.set_index("scenario")[CLOSURE_COLUMNS + ["crude_unserved_Mt"]].add_prefix(f"{label}_"))
    out = pd.concat(tables, axis=1).reset_index()
    first = next(iter(models))
    out = out.sort_values(f"{first}_d_total_bn", ascending=False)
    if "S" in models and "F" in models:
        out["S_minus_F_d_social_bn"] = out["S_d_social_bn"] - out["F_d_social_bn"]
        out["class_changed"] = out["S_classification"] != out["F_classification"]
    return out


# ---------------------------------------------------------------------------
# 4. Sensitivity
# ---------------------------------------------------------------------------
def variants(config: dict) -> list:
    """(parameter, setting, delta, supply headroom) of every Model S run: central first."""
    spec = config["switching"]
    delta = spec["delta_usd_per_t"]
    runs = [("central", f"delta {delta} USD/t, no spare supply", delta, 0.0)]
    runs += [("delta", f"x{m:g} = {delta * m:.2f} USD/t", delta * m, 0.0) for m in spec["delta_multipliers"]]
    runs.append(("supply", f"+{100 * spec['supply_headroom']:g}% (S_i x {1 + spec['supply_headroom']:g})",
                 delta, spec["supply_headroom"]))
    return runs


def sensitivity(network_f, base_f, capacity, config: dict, passages: list) -> tuple:
    """Model S for every variant: baseline check, validation fits and closures (central run included)."""
    checks, fits, closure_rows, cape = [], [], [], []
    for parameter, setting, delta, headroom in variants(config):
        print(f"  Model S, {parameter}: {setting}", flush=True)
        network_s = model_s(network_f, config, delta, headroom)
        base_s = model.solve(network_s, capacity)
        table = bilateral(network_s, base_s)
        tag = {"parameter": parameter, "setting": setting, "delta_usd_per_t": delta, "supply_headroom": headroom}
        checks.append({**tag, **baseline_check(table, network_f, base_f, network_s, base_s)})
        rows, fit = validations({"S": (network_s, base_s)}, capacity, config, passages)
        fits.append(fit.assign(**tag))
        cape.append(rows.assign(**tag))
        closed = closures({"S": (network_s, base_s)}, capacity, config)
        closure_rows.append(closed.assign(**tag))
    return (pd.DataFrame(checks), pd.concat(fits, ignore_index=True), pd.concat(cape, ignore_index=True),
            pd.concat(closure_rows, ignore_index=True))


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = model.load_yaml("config.yaml")
    spec = config["switching"]
    show = scenarios.show
    network_f, capacity, _, calibration = model.baseline(config)
    base_f = model.solve(network_f, capacity)
    network_s = model_s(network_f, config, spec["delta_usd_per_t"])
    base_s = model.solve(network_s, capacity)
    singles = list(model.individual_rows(model.fit_table(base_f, scenarios.reference_levels(config)["pre_crisis"],
                                                         config))["passage"])
    passages = singles + list(config.get("passage_groups") or {})
    models = {"F": (network_f, base_f), "S": (network_s, base_s)}

    print("=" * 70)
    print("PHASE 4d - supplier switching for crude oil (Model S) vs fixed demand (Model F)")
    print("=" * 70)
    crude = crude_pairs(network_f)
    print(f"Model F: s = {calibration['s']:.4f}, Panama friction = {calibration['friction']:.2f} USD/t (Model S uses both)")
    print(f"Crude oil (HS 2709, scaled): {crude['tonnes'].sum() / 1e6:,.1f} Mt in {len(crude)} pairs, "
          f"{crude['o'].nunique()} exporters, {crude['d'].nunique()} importers")
    print(f"Switching premium delta = {spec['delta_usd_per_t']} USD/t (2024 mean |Brent - Dubai|, World Bank Pink Sheet)")
    crude_paths = network_s.paths[network_s.paths["copy"] != ""]
    print(f"Model S: {crude_paths[['o', 'd']].drop_duplicates().shape[0]} exporter-importer pairs with routes, "
          f"{len(crude_paths):,} crude paths (b and e copies); {len(network_s.extra[2])} extra rows")

    table = bilateral(network_s, base_s)
    check = baseline_check(table, network_f, base_f, network_s, base_s)
    print("\n1. Baseline check - Model S vs the BACI bilateral crude pattern (B_ij):")
    for key, value in check.items():
        print(f"   {key:22s} {value:,.4f}" if isinstance(value, float) else f"   {key:22s} {value}")
    moved = table[table["deviation_Mt"].abs() > 0.01].sort_values("deviation_Mt")
    show("   Pairs whose baseline flow changed (Mt/yr):", moved, 2)
    flows = baseline_flows(base_f, base_s, config)
    show("   Baseline flows through the passages, Model F vs Model S (Mt/yr):", flows, 1)

    print("\n2. Validations (relative caps, primary), Model F vs Model S:", flush=True)
    rows, fits = validations(models, capacity, config, passages)
    show("   Observed vs modeled % change at the compared passages:", rows[[
        "validation", "passage", "capped", "observed_change_vs_pre_crisis_pct", "observed_change_vs_jan_oct_2023_pct",
        "F_change_pct", "S_change_pct", "F_energy_change_pct", "S_energy_change_pct"]], 1)
    show("   Fit on the compared, uncapped passages (MAE in percentage points, number of same signs):", fits, 1)

    print("\n3. Closures, Model F vs Model S:", flush=True)
    closed = closures(models, capacity, config)
    show("", closed[["scenario", "F_d_social_bn", "S_d_social_bn", "S_minus_F_d_social_bn", "F_rerouting_bn",
                     "S_rerouting_bn", "F_net_lost_trade_bn", "S_net_lost_trade_bn", "F_substitutability_index",
                     "S_substitutability_index", "F_classification", "S_classification", "class_changed",
                     "F_crude_unserved_Mt", "S_crude_unserved_Mt"]], 2)

    print("\n4. Sensitivity (delta x 0, x 2; supply + 5%):", flush=True)
    checks, fits_s, rows_s, closed_s = sensitivity(network_f, base_f, capacity, config, passages)
    show("   Baseline check:", checks.drop(columns=["total_cost_F_bn"]), 3)
    cape = rows_s[rows_s["passage"].isin(["south_africa", "se_asian_straits"])]
    show("   Cape and Southeast Asian straits (% change):", cape[["parameter", "setting", "validation", "passage",
                                                                 "observed_change_vs_pre_crisis_pct",
                                                                 "S_change_pct"]], 1)
    show("   Closures - change in social cost (bn USD/yr) and index:",
         closed_s.pivot_table(index="scenario", columns="setting", values="S_d_social_bn", sort=False)
         .rename_axis("scenario").reset_index(), 2)

    table.to_csv(TABLES / "switching_baseline_bilateral.csv", index=False)
    pd.DataFrame([check]).to_csv(TABLES / "switching_baseline_check.csv", index=False)
    flows.to_csv(TABLES / "switching_baseline_flows.csv", index=False)
    rows.to_csv(TABLES / "switching_validation.csv", index=False)
    fits.to_csv(TABLES / "switching_validation_fit.csv", index=False)
    closed.to_csv(TABLES / "switching_closures.csv", index=False)
    checks.to_csv(TABLES / "switching_sensitivity_baseline.csv", index=False)
    fits_s.to_csv(TABLES / "switching_sensitivity_validation_fit.csv", index=False)
    rows_s.to_csv(TABLES / "switching_sensitivity_validation.csv", index=False)
    closed_s.to_csv(TABLES / "switching_sensitivity_closures.csv", index=False)
    print(f"\nWrote switching_*.csv to {TABLES}")


if __name__ == "__main__":
    main()
