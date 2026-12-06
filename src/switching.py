"""
Phase 4d: supplier switching for crude oil, HS 2709 only ("Model S"; SPEC.md §6d).

Model F (fixed demand, Phases 3-4c) is the MAIN model. Model S is a robustness check.

Model F
-------
Every pair k = (exporter region i, importer region j, class) must ship its own baseline
tonnes d[k]. If Hormuz closes, a Japanese refinery that bought Gulf crude cannot buy
American crude instead: the Gulf crude is simply lost.

Model S (this file)
-------------------
For crude oil only, every importer UNIT j needs D_j tonnes, from ANY exporter unit i.

Units (Checkpoint 4d review, step c: the ban on imports of Russian crude oil)
    exporter unit = the exporter region, except that Russia's crude gets its own unit "<region>:RUS"
    importer unit = the importer region, except that the countries that ban Russian crude imports
                    (EU27, UK, US, Canada; config switching.sanctions) get their own unit "<region>:ban"

    S_i  = baseline crude exports of unit i      (supply; no spare capacity in the base case)
    D_j  = baseline crude imports of unit j      (demand)
    B_ij = baseline crude tonnes from i to j     (the BACI bilateral pattern)
    (all three scaled by the same s as everything else)

The flow from i to j may use any of the existing routes of their regions (sea routes, bypass
pipelines, Central Asian gateways). It is split into two parts:

    b_ij  <= B_ij   the baseline relationship, no premium
    e_ij  >= 0      new or expanded relationships, which pay a switching premium delta per tonne;
                    a banned pair (Russian unit -> banning unit) has no e_ij at all

delta = 2024 average |Brent - Dubai| price spread (World Bank Pink Sheet) in USD/t
(config switching.delta_usd_per_t; src/download_pinksheet.py). delta is taken from the source
and NOT tuned to the 2026 observations, so validation B stays out-of-sample.

The LP of Model S = the LP of Model F (model.py) with these changes, crude oil only:

    demand rows:   sum_i sum_r (b_ijr + e_ijr) + u_j = D_j              for every importer unit j
    supply rows:   sum_j sum_r (b_ijr + e_ijr) <= S_i x (1 + headroom)  for every exporter unit i
    B rows:        sum_r b_ijr <= B_ij                                  for every baseline pair
    ship size:     sum of (b + e) on Panama routes of (i, j) <= panama share x sum of (b + e) of (i, j)
    + all chokepoint, pipeline and gateway capacity rows, unchanged.

    cost of b_ijr = c[r] + t_ij;   cost of e_ijr = c[r] + t_ij + delta

Calibration (Checkpoint 4d review, step b): the pair terms t_ij
---------------------------------------------------------------
Without t, Model S does not reproduce the BACI pattern at baseline: some importers buy from a
cheaper exporter than the one they really buy from. t_ij is a cost per tonne of pair (i, j) that
the model does not see (term contracts, crude quality, ownership, ...). It is found by INVERSE
optimisation: the smallest terms (sum of |t_ij|) for which the BACI pattern x = B is optimal.

An LP solution is optimal when there are prices (duals) with which no variable has a negative
reduced cost and every used variable has a reduced cost of 0. We take the prices of the capacity
rows (pi) from the Model F baseline, which ships exactly B. Then:

    C_ij = what one more tonne from i to j costs at the Model F prices: min over routes of
           (c[r] + sum of pi over the rows r crosses); if the pair's cheapest route crosses Panama,
           only the Panama-eligible share can use it: C = share x c_Panama + (1 - share) x c_other.

    Unknowns: t_ij (free), the importer price lambda_j, the exporter price a_i >= 0 (scarce supply)
    and m_ij in [0, delta - margin] (the value of the baseline relationship). Conditions:
      pair in the baseline (B_ij > 0):  lambda_j - a_i - t_ij - m_ij  = C_ij           (b used, cost 0)
      new pair (B_ij = 0):              lambda_j - a_i - t_ij        <= C_ij + delta - margin  (e unused)
      importer:                         lambda_j                     <= P_j - margin   (no unserved)
    Objective: minimise sum |t_ij|.
    The margin (config switching.calibration) makes every unused option strictly dearer, so B is the
    ONLY optimal pattern. delta applies only to new or expanded flows, as before.

Every other class keeps Model F exactly. Model S uses Model F's s and Panama friction f.
delta and t count as real costs (like a shipping cost), so they are part of the rerouting cost.

What this script reports (outputs/tables/switching_*.csv)
---------------------------------------------------------
1. Baseline check: the BACI pattern vs Model S without calibration (sanctions only, "S0") and
   with calibration ("S"); the fitted terms t (distribution, largest).
2. Validations A (Red Sea 2024) and B (2026 stages) with Model F, S0 and S side by side.
3. Closures (SPEC §4.3, §4.5) with Model F and Model S.
4. Sensitivity: delta x 0 and x 2, supply + 5% (t re-fitted in every run).

Run from the project folder:   python src/switching.py
"""

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.optimize import linprog

import gateways
import model
import pipelines
import scenarios

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES = PROJECT_ROOT / "outputs" / "tables"
CRUDE_CLASS = "liquid_bulk"
ANY = "any"          # exporter column of an importer unit: it may buy from any exporter
RUSSIA = ":RUS"      # suffix of Russia's supply units
BAN = ":ban"         # suffix of the demand units of the countries that ban Russian crude imports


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


def region_of(unit: str) -> str:
    """'BALTIC:RUS' -> 'BALTIC';  'EU_N:ban' -> 'EU_N';  'GULF' -> 'GULF'."""
    return unit.split(":")[0]


def unit_pairs(crude: pd.DataFrame, config: dict) -> pd.DataFrame:
    """
    The baseline crude trade between supply units and demand units (one row per unit pair).
    B of a unit pair = the region pair's scaled tonnes x the unit pair's share of the region pair's
    BACI tonnes (data/processed/demand_countries.csv). Value per tonne and penalty: the region
    pair's, so that every route of a unit pair costs exactly what it costs in Model F.
    """
    rules = config["switching"]["sanctions"]
    countries = model.read_processed(config, "demand_countries.csv")
    rows = countries[countries["crude"].astype(bool)]
    rows = rows.assign(exporter=np.where(rows["iso3_o"] == rules["exporter"], rows["o"] + RUSSIA, rows["o"]),
                       importer=np.where(rows["iso3_d"].isin(rules["importers"]), rows["d"] + BAN, rows["d"]))
    units = rows.groupby(["o", "d", "exporter", "importer"], as_index=False)["tonnes"].sum()
    total = units.groupby(["o", "d"])["tonnes"].transform("sum")
    count = units.groupby(["o", "d"])["tonnes"].transform("size")
    share = np.where(total > 0, units["tonnes"] / total.where(total > 0), 1.0 / count)
    columns = ["o", "d", "tonnes", "value_usd", "value_per_tonne_usd", "penalty", "cheapest_route_cost"]
    units = units.drop(columns="tonnes").merge(crude[columns], on=["o", "d"])
    units["tonnes"] = units["tonnes"] * share
    units["value_usd"] = units["value_usd"] * share
    if abs(units["tonnes"].sum() - crude["tonnes"].sum()) > 1e-6 * crude["tonnes"].sum():
        raise RuntimeError("Crude tonnes were lost when splitting region pairs into unit pairs")
    return units


def candidates(units: pd.DataFrame) -> pd.DataFrame:
    """
    Every (exporter unit i, importer unit j) in different regions, as rows shaped like demand.csv:
    tonnes = B_ij (0 for a new pair); value per tonne = the pair's own, or for a new pair the
    exporter unit's average crude value per tonne (tonne-weighted).
    banned = True for a Russian supply unit and a banning demand unit.
    """
    own = units.set_index(["exporter", "importer"])
    exporter_value = weighted_mean(units, "value_per_tonne_usd", "exporter")
    rows = []
    for i in sorted(units["exporter"].unique()):
        for j in sorted(units["importer"].unique()):
            o, d = region_of(i), region_of(j)
            if o == d:
                continue
            seen = (i, j) in own.index
            rows.append({"o": o, "d": d, "exporter": i, "importer": j,
                         "banned": i.endswith(RUSSIA) and j.endswith(BAN),
                         "class": CRUDE_CLASS, "energy": True, "crude": True,
                         "tonnes": own.loc[(i, j), "tonnes"] if seen else 0.0,
                         "value_usd": own.loc[(i, j), "value_usd"] if seen else 0.0,
                         "value_per_tonne_usd": own.loc[(i, j), "value_per_tonne_usd"] if seen else exporter_value[i]})
    return pd.DataFrame(rows)


def candidate_paths(table: pd.DataFrame, config: dict, friction: float) -> pd.DataFrame:
    """
    All routes of every candidate unit pair whose regions have at least one route (sea routes,
    bypass pipelines, Central Asian gateways), with Model F's route costs (Panama friction included).
    Returns the paths with columns o, d, exporter, importer, banned, B (baseline tonnes) and the cost parts.
    """
    routes = model.read_processed(config, "routes.csv", keep_default_na=False)
    full = gateways.with_gateway_routes(pipelines.with_pipeline_routes(routes, config), config)
    have = set(zip(full["o"], full["d"]))
    usable = table[[(o, d) in have for o, d in zip(table["o"], table["d"])]].reset_index(drop=True)
    built = model.with_friction(model.build_network(usable, routes, config), friction)
    labels = built.pairs[["k", "tonnes", "exporter", "importer", "banned"]].rename(columns={"tonnes": "B"})
    return built.paths.merge(labels, on="k")


def importer_units(units: pd.DataFrame) -> pd.DataFrame:
    """One demand row per importer unit j: D_j, value, and the tonne-weighted mean penalty."""
    grouped = units.groupby("importer")
    table = pd.DataFrame({"tonnes": grouped["tonnes"].sum(), "value_usd": grouped["value_usd"].sum(),
                          "value_per_tonne_usd": weighted_mean(units, "value_per_tonne_usd", "importer"),
                          "penalty": weighted_mean(units, "penalty", "importer"),
                          "cheapest_route_cost": weighted_mean(units, "cheapest_route_cost", "importer")})
    table = table.reset_index()
    table["d"] = table["importer"].map(region_of)
    return table.assign(o=ANY, **{"class": CRUDE_CLASS}, energy=True, crude=True, panama_share=np.nan)


def extra_rows(paths: pd.DataFrame, supply: pd.Series, headroom: float, share: float) -> tuple:
    """
    The extra "<=" rows of Model S over the paths (only crude paths have entries):
      supply_<i>:     all crude paths leaving exporter unit i               <= S_i x (1 + headroom)
      b_<i>_<j>:      the b-copies of unit pair (i, j)                      <= B_ij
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

    for i, group in paths[crude].groupby("exporter"):
        add_row(f"supply_{i}", group.index, np.ones(len(group)), supply[i] * (1 + headroom))
    b_paths = paths[paths["copy"] == "b"]
    for (i, j), group in b_paths.groupby(["exporter", "importer"]):
        add_row(f"b_{i}_{j}", group.index, np.ones(len(group)), group["B"].iloc[0])
    for (i, j), group in paths[crude].groupby(["exporter", "importer"]):
        through = np.array(["panama" in ps for ps in group["passages"]])
        if through.any():
            add_row(f"panama_{i}_{j}", group.index, np.where(through, 1 - share, -share), 0.0)
    matrix = sparse.csr_matrix((values, (rows, columns)), shape=(len(names), len(paths)))
    return matrix, np.array(limits), names


def model_s(network: model.Network, config: dict, delta: float, headroom: float = 0.0,
            terms: pd.DataFrame = None) -> model.Network:
    """
    Model S built from the calibrated (scaled, Panama friction) Model F network.
    Paths get new columns: copy ("" = not crude, "b" = baseline relationship, "e" = new or
    expanded, pays delta), exporter / importer (units), switching (delta on e-copies, else 0) and
    calibration (the pair term t_ij from `terms`, see calibrate_terms; 0 without terms).
    """
    crude = crude_pairs(network)
    units = unit_pairs(crude, config)
    others = network.pairs[~network.pairs["crude"].astype(bool)]
    demand_units = importer_units(units)
    pairs = pd.concat([others.drop(columns="k"), demand_units], ignore_index=True)
    pairs["k"] = pairs.index
    new_k = pd.Series(range(len(others)), index=others["k"])
    unit_k = pd.Series(range(len(others), len(pairs)), index=demand_units["importer"].to_numpy())

    plain = network.paths[network.paths["k"].isin(others["k"])].copy()
    plain["k"] = plain["k"].map(new_k)
    plain = plain.assign(copy="", B=0.0, exporter="", importer="", banned=False)
    found = candidate_paths(candidates(units), config, network.friction)
    found["k"] = found["importer"].map(unit_k)
    b_copy = found[found["B"] > 0].assign(copy="b")
    e_copy = found[~found["banned"]].assign(copy="e")
    paths = pd.concat([plain, b_copy, e_copy], ignore_index=True)
    paths["switching"] = np.where(paths["copy"] == "e", delta, 0.0)
    paths["calibration"] = 0.0
    paths = paths.sort_values(["k", "copy", "exporter", "route_id"]).reset_index(drop=True)
    paths["cost"] = model.total_cost(paths)

    supply = units.groupby("exporter")["tonnes"].sum()
    share = config["costs"]["panama_eligible_share"][CRUDE_CLASS]
    extra = extra_rows(paths, supply, headroom, share)
    built = replace(network, pairs=pairs, paths=paths, crosses=model.crossing_matrix(paths), extra=extra)
    return with_terms(built, terms) if terms is not None else built


def with_terms(network_s: model.Network, terms: pd.DataFrame) -> model.Network:
    """The same Model S with the calibrated pair terms t_ij (USD/t) on both copies of every pair."""
    lookup = dict(zip(zip(terms["exporter"], terms["importer"]), terms["t_usd_per_t"]))
    paths = network_s.paths.assign(calibration=[lookup.get((i, j), 0.0)
                                                for i, j in zip(network_s.paths["exporter"], network_s.paths["importer"])])
    paths["cost"] = model.total_cost(paths)
    return replace(network_s, paths=paths)


# ---------------------------------------------------------------------------
# Calibration of the pair terms t_ij (inverse optimisation)
# ---------------------------------------------------------------------------
def effective_costs(network_s: model.Network, base_f: model.Solution, config: dict) -> pd.DataFrame:
    """
    C_ij for every unit pair with routes: the cost of one more tonne from i to j at the prices of
    the Model F baseline (pi = the shadow prices of the capacity rows):
        c_hat[r] = c[r] (without delta and t) + sum of pi over the capacity rows that r crosses
        C_ij     = min c_hat over the routes that avoid Panama, or, if a Panama route is cheaper,
                   share x (cheapest Panama route) + (1 - share) x (cheapest other route),
                   because only the Panama-eligible share of the pair may use Panama.
    """
    paths = network_s.paths
    with_b = set(zip(paths.loc[paths["copy"] == "b", "exporter"], paths.loc[paths["copy"] == "b", "importer"]))
    pairs = list(zip(paths["exporter"], paths["importer"]))
    no_b = np.array([p not in with_b for p in pairs])
    pick = (paths["copy"] == "b").to_numpy() | ((paths["copy"] == "e").to_numpy() & no_b)
    priced = paths[pick]
    prices = base_f.shadow_price.reindex(network_s.crosses.index, fill_value=0.0).to_numpy()
    crosses = network_s.crosses.to_numpy()[:, priced.index.to_numpy()]
    table = pd.DataFrame({"exporter": priced["exporter"].to_numpy(), "importer": priced["importer"].to_numpy(),
                          "B": priced["B"].to_numpy(), "banned": priced["banned"].to_numpy(),
                          "c_hat": (priced["cost"] - priced["switching"] - priced["calibration"]).to_numpy()
                          + prices @ crosses,
                          "panama": [("panama" in ps) for ps in priced["passages"]]})
    keys = ["exporter", "importer"]
    out = table.groupby(keys).agg(B=("B", "first"), banned=("banned", "first"))
    other = table[~table["panama"]].groupby(keys)["c_hat"].min()
    panama = table[table["panama"]].groupby(keys)["c_hat"].min()
    out["c_other"], out["c_panama"] = other, panama
    share = config["costs"]["panama_eligible_share"][CRUDE_CLASS]
    blend = share * out["c_panama"] + (1 - share) * out["c_other"]
    out["C_usd_per_t"] = np.where(out["c_panama"] < out["c_other"], blend, out["c_other"])
    return out.reset_index()


def calibrate_terms(network_s: model.Network, base_f: model.Solution, config: dict, delta: float,
                    headroom: float = 0.0) -> pd.DataFrame:
    """
    The pair terms t_ij of smallest total size sum |t_ij| that make the BACI pattern the only
    optimal pattern of Model S at baseline (the conditions are in the docstring at the top).
    The LP variables are t = t_plus - t_minus (both >= 0), lambda_j, a_i and m_ij.
    With spare supply (headroom > 0) the supply rows cannot bind, so a_i = 0.
    """
    margin = config["switching"]["calibration"]["margin_usd_per_t"]
    table = effective_costs(network_s, base_f, config)
    table = table[table["C_usd_per_t"].notna()].reset_index(drop=True)   # a pair with Panama routes only cannot ship
    units = network_s.pairs[network_s.pairs["crude"].astype(bool)].set_index("importer")
    exporters, importers = sorted(table["exporter"].unique()), sorted(table["importer"].unique())
    n, n_j, n_i = len(table), len(importers), len(exporters)
    col_j = n * 2 + table["importer"].map({j: x for x, j in enumerate(importers)}).to_numpy()
    col_i = n * 2 + n_j + table["exporter"].map({i: x for x, i in enumerate(exporters)}).to_numpy()
    col_m = n * 2 + n_j + n_i + np.arange(n)
    pair = np.arange(n)
    seen = (table["B"] > 0).to_numpy()

    def rows_for(mask, with_m):
        """lambda_j - a_i - t_plus + t_minus (- m) for the pairs in mask: one row per pair."""
        p = pair[mask]
        r = np.arange(len(p))
        cols = [col_j[p], col_i[p], p, n + p] + ([col_m[p]] if with_m else [])
        vals = [1.0, -1.0, -1.0, 1.0] + ([-1.0] if with_m else [])
        data = np.concatenate([np.full(len(p), v) for v in vals])
        return sparse.csr_matrix((data, (np.tile(r, len(cols)), np.concatenate(cols))),
                                 shape=(len(p), 2 * n + n_j + n_i + n))

    new = ~seen
    a_upper = 0.0 if headroom > 0 else None
    m_upper = max(delta - margin, 0.0)
    penalty = units["penalty"].reindex(importers).to_numpy()
    bounds = ([(0, None)] * (2 * n) + [(None, p - margin) for p in penalty] + [(0, a_upper)] * n_i
              + [(0, m_upper if s else 0.0) for s in seen])
    cost = np.concatenate([np.ones(2 * n), np.zeros(n_j + n_i + n)])
    result = linprog(cost, A_eq=rows_for(seen, True), b_eq=table.loc[seen, "C_usd_per_t"].to_numpy(),
                     A_ub=rows_for(new, False), b_ub=(table.loc[new, "C_usd_per_t"] + delta - margin).to_numpy(),
                     bounds=bounds, method="highs")
    if result.status != 0:
        raise RuntimeError(f"Calibration LP not solved: {result.message}")
    z = result.x
    table["t_usd_per_t"] = np.round(z[:n] - z[n:2 * n], 6)
    table["lambda_j"] = z[col_j]
    table["a_i"] = z[col_i]
    table["m_ij"] = np.where(seen, z[col_m], np.nan)
    table["B_Mt"] = table["B"] / 1e6
    return table.drop(columns="B")


def terms_summary(terms: pd.DataFrame) -> dict:
    """The distribution of the fitted terms t (USD/t): how many, how large, and on how many tonnes."""
    nonzero = terms[terms["t_usd_per_t"].abs() > 0.005]
    seen = terms[terms["B_Mt"] > 0]
    weights = seen["B_Mt"]
    return {"unit_pairs": len(terms), "terms_nonzero": len(nonzero),
            "nonzero_on_baseline_pairs": int((nonzero["B_Mt"] > 0).sum()),
            "nonzero_on_new_pairs": int((nonzero["B_Mt"] == 0).sum()),
            "baseline_Mt_with_nonzero_term": float(nonzero["B_Mt"].sum()),
            "sum_abs_t": float(terms["t_usd_per_t"].abs().sum()),
            "tonne_weighted_mean_abs_t_baseline": float((seen["t_usd_per_t"].abs() * weights).sum() / weights.sum()),
            "t_min": float(terms["t_usd_per_t"].min()), "t_p10_nonzero": float(nonzero["t_usd_per_t"].quantile(0.1)),
            "t_median_nonzero": float(nonzero["t_usd_per_t"].median()),
            "t_p90_nonzero": float(nonzero["t_usd_per_t"].quantile(0.9)), "t_max": float(terms["t_usd_per_t"].max()),
            "pairs_from_1Mt": int((terms["B_Mt"] >= 1).sum()),
            "max_abs_t_pairs_from_1Mt": float(terms.loc[terms["B_Mt"] >= 1, "t_usd_per_t"].abs().max()),
            "share_of_baseline_Mt_with_abs_t_over_5": float(seen.loc[seen["t_usd_per_t"].abs() > 5, "B_Mt"].sum()
                                                            / weights.sum())}


def calibrated(network_f, base_f, capacity, config: dict, delta: float, headroom: float = 0.0) -> tuple:
    """Model S without terms (S0), the fitted terms, Model S with them (S), and both baseline solutions."""
    network_s0 = model_s(network_f, config, delta, headroom)
    terms = calibrate_terms(network_s0, base_f, config, delta, headroom)
    network_s = with_terms(network_s0, terms)
    return network_s0, terms, network_s, model.solve(network_s0, capacity), model.solve(network_s, capacity)


# ---------------------------------------------------------------------------
# 1. Baseline check
# ---------------------------------------------------------------------------
def bilateral(network_s: model.Network, solution: model.Solution) -> pd.DataFrame:
    """Model S crude flows per (exporter unit, importer unit): b, e and total, next to B_ij (Mt/yr)."""
    paths = network_s.paths.assign(x=solution.x)
    crude = paths[paths["copy"] != ""]
    keys = ["exporter", "importer"]
    flows = crude.pivot_table(index=keys, columns="copy", values="x", aggfunc="sum", fill_value=0.0)
    flows = flows.reindex(columns=["b", "e"], fill_value=0.0)
    info = crude.groupby(keys).agg(B=("B", "max"), banned=("banned", "first"), t=("calibration", "first"))
    table = pd.DataFrame({"banned": info["banned"], "B_Mt": info["B"] / 1e6, "b_Mt": flows["b"] / 1e6,
                          "e_Mt": flows["e"] / 1e6, "t_usd_per_t": info["t"]})
    table["model_s_Mt"] = table["b_Mt"] + table["e_Mt"]
    table["deviation_Mt"] = table["model_s_Mt"] - table["B_Mt"]
    return table.reset_index()


def baseline_check(table: pd.DataFrame, network_s, base_f, base_s) -> dict:
    """
    How far Model S's baseline is from the BACI bilateral pattern:
      moved = half the sum of |Model S - B| over all unit pairs = crude tonnes that changed supplier.
    """
    total = table["B_Mt"].sum()
    moved = table["deviation_Mt"].abs().sum() / 2
    changed = table[table["deviation_Mt"].abs() > 0.01]
    return {"crude_Mt": total, "moved_Mt": moved, "moved_share": moved / total,
            "largest_abs_deviation_Mt": table["deviation_Mt"].abs().max(),
            "e_flow_Mt": table["e_Mt"].sum(), "pairs_changed": len(changed),
            "baseline_pairs": int((table["B_Mt"] > 0).sum()),
            "new_pairs_used": int(((table["B_Mt"] == 0) & (table["model_s_Mt"] > 0.01)).sum()),
            "banned_Mt": table.loc[table["banned"], "model_s_Mt"].sum(),
            "crude_unserved_Mt": crude_unserved(network_s, base_s) / 1e6,
            "total_cost_F_bn": base_f.objective / 1e9, "total_cost_S_bn": base_s.objective / 1e9}


def crude_unserved(network: model.Network, solution: model.Solution) -> float:
    """Unserved crude tonnes (Model F: crude pairs; Model S: importer units)."""
    return float(solution.u[network.pairs["crude"].astype(bool).to_numpy()].sum())


def baseline_flows(models: dict, config: dict) -> pd.DataFrame:
    """Baseline tonnes through every passage and group, one column per model (Mt/yr), and % change vs F."""
    flows = {label: scenarios.modeled_flows(base, config)["all"] / 1e6 for label, (_, base) in models.items()}
    table = pd.DataFrame({f"model_{label}_Mt": f for label, f in flows.items()})
    for label in list(models)[1:]:
        table[f"{label}_vs_F_pct"] = 100 * (table[f"model_{label}_Mt"] / table["model_F_Mt"] - 1)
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
    """Model S for every variant (terms re-fitted each time): baseline check, validation fits and closures."""
    checks, fits, closure_rows, cape, summaries = [], [], [], [], []
    for parameter, setting, delta, headroom in variants(config):
        print(f"  Model S, {parameter}: {setting}", flush=True)
        _, terms, network_s, _, base_s = calibrated(network_f, base_f, capacity, config, delta, headroom)
        table = bilateral(network_s, base_s)
        tag = {"parameter": parameter, "setting": setting, "delta_usd_per_t": delta, "supply_headroom": headroom}
        checks.append({**tag, **baseline_check(table, network_s, base_f, base_s)})
        summaries.append({**tag, **terms_summary(terms)})
        rows, fit = validations({"S": (network_s, base_s)}, capacity, config, passages)
        fits.append(fit.assign(**tag))
        cape.append(rows.assign(**tag))
        closed = closures({"S": (network_s, base_s)}, capacity, config)
        closure_rows.append(closed.assign(**tag))
    checks = pd.DataFrame(checks).merge(pd.DataFrame(summaries), on=["parameter", "setting", "delta_usd_per_t",
                                                                     "supply_headroom"])
    return checks, pd.concat(fits, ignore_index=True), pd.concat(cape, ignore_index=True), \
        pd.concat(closure_rows, ignore_index=True)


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
    delta = spec["delta_usd_per_t"]
    network_s0, terms, network_s, base_s0, base_s = calibrated(network_f, base_f, capacity, config, delta)
    singles = list(model.individual_rows(model.fit_table(base_f, scenarios.reference_levels(config)["pre_crisis"],
                                                         config))["passage"])
    passages = singles + list(config.get("passage_groups") or {})
    models = {"F": (network_f, base_f), "S0": (network_s0, base_s0), "S": (network_s, base_s)}

    print("=" * 70)
    print("PHASE 4d - supplier switching for crude oil (Model S) vs fixed demand (Model F, the main model)")
    print("=" * 70)
    crude = crude_pairs(network_f)
    units = unit_pairs(crude, config)
    print(f"Model F: s = {calibration['s']:.4f}, Panama friction = {calibration['friction']:.2f} USD/t (Model S uses both)")
    print(f"Crude oil (HS 2709, scaled): {crude['tonnes'].sum() / 1e6:,.1f} Mt in {len(crude)} region pairs; "
          f"{units['exporter'].nunique()} supply units, {units['importer'].nunique()} demand units, "
          f"{len(units)} unit pairs in the baseline")
    russian = units[units["exporter"].str.endswith(RUSSIA)]
    print(f"Russian crude: {russian['tonnes'].sum() / 1e6:,.1f} Mt, of which to banning countries (BACI 2024, "
          f"kept up to B): {russian.loc[russian['importer'].str.endswith(BAN), 'tonnes'].sum() / 1e6:,.2f} Mt")
    print(f"Switching premium delta = {delta} USD/t (2024 mean |Brent - Dubai|, World Bank Pink Sheet)")
    crude_paths = network_s.paths[network_s.paths["copy"] != ""]
    print(f"Model S: {crude_paths[['exporter', 'importer']].drop_duplicates().shape[0]} unit pairs with routes, "
          f"{len(crude_paths):,} crude paths (b and e copies); {len(network_s.extra[2])} extra rows")

    print("\n1. Baseline check - Model S vs the BACI bilateral crude pattern (B_ij):")
    table0, table = bilateral(network_s0, base_s0), bilateral(network_s, base_s)
    checks = pd.DataFrame([{"model": "S0 (sanctions, no calibration)", **baseline_check(table0, network_s0, base_f, base_s0)},
                           {"model": "S (sanctions + calibrated terms)", **baseline_check(table, network_s, base_f, base_s)}])
    show("", checks, 4)
    moved = table0[table0["deviation_Mt"].abs() > 0.01].sort_values("deviation_Mt")
    show("   S0: unit pairs whose baseline flow changed (Mt/yr):", moved, 2)
    summary = terms_summary(terms)
    print("\n   Fitted pair terms t (USD/t):")
    for key, value in summary.items():
        print(f"   {key:38s} {value:,.3f}" if isinstance(value, float) else f"   {key:38s} {value}")
    columns = ["exporter", "importer", "banned", "B_Mt", "C_usd_per_t", "t_usd_per_t"]
    show("   Largest negative terms (observed pairs made cheaper):", terms.nsmallest(12, "t_usd_per_t")[columns], 2)
    show("   Largest positive terms (pairs made dearer):", terms.nlargest(12, "t_usd_per_t")[columns], 2)
    large = terms[terms["B_Mt"] >= 1]
    show("   Pairs of at least 1 Mt: largest terms in absolute value:",
         large.reindex(large["t_usd_per_t"].abs().sort_values(ascending=False).index).head(15)[columns], 2)
    flows = baseline_flows(models, config)
    show("   Baseline flows through the passages (Mt/yr):", flows, 1)

    print("\n2. Validations (relative caps, primary), Model F vs S0 vs S:", flush=True)
    rows, fits = validations(models, capacity, config, passages)
    show("   Observed vs modeled % change at the compared passages:", rows[[
        "validation", "passage", "capped", "observed_change_vs_pre_crisis_pct", "observed_change_vs_jan_oct_2023_pct",
        "F_change_pct", "S0_change_pct", "S_change_pct"]], 1)
    show("   Fit on the compared, uncapped passages (MAE in percentage points, number of same signs):", fits, 1)

    print("\n3. Closures, Model F vs Model S:", flush=True)
    closed = closures({"F": models["F"], "S": models["S"]}, capacity, config)
    show("", closed[["scenario", "F_d_social_bn", "S_d_social_bn", "S_minus_F_d_social_bn", "F_rerouting_bn",
                     "S_rerouting_bn", "F_net_lost_trade_bn", "S_net_lost_trade_bn", "F_substitutability_index",
                     "S_substitutability_index", "F_classification", "S_classification", "class_changed",
                     "F_crude_unserved_Mt", "S_crude_unserved_Mt"]], 2)

    print("\n4. Sensitivity (delta x 0, x 2; supply + 5%; terms re-fitted in every run):", flush=True)
    checks_s, fits_s, rows_s, closed_s = sensitivity(network_f, base_f, capacity, config, passages)
    show("   Baseline check and terms:", checks_s.drop(columns=["total_cost_F_bn"]), 3)
    cape = rows_s[rows_s["passage"].isin(["south_africa", "se_asian_straits"])]
    show("   Cape and Southeast Asian straits (% change):", cape[["parameter", "setting", "validation", "passage",
                                                                 "observed_change_vs_pre_crisis_pct",
                                                                 "S_change_pct"]], 1)
    show("   Closures - change in social cost (bn USD/yr):",
         closed_s.pivot_table(index="scenario", columns="setting", values="S_d_social_bn", sort=False)
         .rename_axis("scenario").reset_index(), 2)

    table.merge(table0[["exporter", "importer", "model_s_Mt", "deviation_Mt"]].rename(
        columns={"model_s_Mt": "s0_Mt", "deviation_Mt": "s0_deviation_Mt"}), on=["exporter", "importer"], how="outer") \
        .to_csv(TABLES / "switching_baseline_bilateral.csv", index=False)
    checks.to_csv(TABLES / "switching_baseline_check.csv", index=False)
    terms.to_csv(TABLES / "switching_calibration.csv", index=False)
    pd.DataFrame([summary]).to_csv(TABLES / "switching_calibration_summary.csv", index=False)
    flows.to_csv(TABLES / "switching_baseline_flows.csv", index=False)
    rows.to_csv(TABLES / "switching_validation.csv", index=False)
    fits.to_csv(TABLES / "switching_validation_fit.csv", index=False)
    closed.to_csv(TABLES / "switching_closures.csv", index=False)
    checks_s.to_csv(TABLES / "switching_sensitivity_baseline.csv", index=False)
    fits_s.to_csv(TABLES / "switching_sensitivity_validation_fit.csv", index=False)
    rows_s.to_csv(TABLES / "switching_sensitivity_validation.csv", index=False)
    closed_s.to_csv(TABLES / "switching_sensitivity_closures.csv", index=False)
    print(f"\nWrote switching_*.csv to {TABLES}")


if __name__ == "__main__":
    main()
