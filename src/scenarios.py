"""
Phase 4: validation and scenarios (SPEC.md §4.1-4.6).

Every scenario starts from the calibrated baseline (model.baseline) and
changes only chokepoint capacities. The LP then finds the cheapest new plan.

    validation A (4.1)  Bab-el-Mandeb and Panama capped (2024)
    validation B (4.2)  Hormuz + Bab-el-Mandeb capped after 2026-03-02, then again
                        with their levels after 2026-07-20 (and the Bosporus, by the rule below)
    closure value (4.3) one capacitated chokepoint at a time set to 0, split into
                        rerouting cost and net lost trade; substitutability index =
                        net lost trade / change in social cost; non-substitutable if > 0.5,
                        "borderline" if between 0.45 and 0.55
    value curves (4.4)  one chokepoint's capacity from 100% to 0% in 10% steps
    combined (4.5)      several chokepoints closed together
    incidence (4.6)     each pair's cost change shared out to its countries

Observed numbers. "Level" of a chokepoint in a window = mean daily PortWatch
tonnes in the window x 365. Observed % change = level in the window / level in a
reference window - 1, reported against two reference windows:
    pre_crisis    2019-01 to 2023-10 (the window the baseline is calibrated to),
    jan_oct_2023  the last pre-crisis months (removes most of the 2019-2023 trade growth).
Modeled % change = scenario flow / baseline flow - 1.

How a capped chokepoint's capacity is set:
    relative (primary):    Cap = modeled baseline flow x (level in window / level in reference window)
    absolute (robustness): Cap = observed level in the window
The relative cap gives the model the observed PERCENTAGE cut; the absolute cap gives
it the observed TONNES (which is a bigger cut where the model's baseline is too high).
Which chokepoints are capped: the ones listed in config, plus every capacitated
chokepoint whose observed change in the window is larger than +-20%, except the
ones being compared (Suez, Cape of Good Hope, Southeast Asian straits).

The validations use no number fitted to 2024 or 2026: only the baseline was
calibrated (s and the Panama friction), so they are out-of-sample tests.

Run from the project folder:   python src/scenarios.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

import model

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES = PROJECT_ROOT / "outputs" / "tables"
FIGURES = PROJECT_ROOT / "outputs" / "figures"


# ---------------------------------------------------------------------------
# Observed levels and passage groups
# ---------------------------------------------------------------------------
def with_groups(values: pd.Series, config: dict) -> pd.Series:
    """Add one entry per passage group (e.g. se_asian_straits = malacca + sunda): the sum of its members."""
    groups = config.get("passage_groups") or {}
    extra = pd.Series({name: values.reindex(members).fillna(0.0).sum() for name, members in groups.items()},
                      dtype=float)
    return pd.concat([values, extra])


def observed_level(config: dict, start: str, end: str) -> pd.Series:
    """Observed tonnes per year at every passage (and group) in a window: mean daily tonnes x 365."""
    return with_groups(model.observed_annual(model.daily_tonnes(config, start, end), config), config)


def reference_levels(config: dict) -> dict:
    """Observed levels in each reference window of config scenarios.reference_windows."""
    return {name: observed_level(config, *window)
            for name, window in config["scenarios"]["reference_windows"].items()}


def with_capacities(capacity: pd.Series, changes: dict) -> pd.Series:
    """A copy of the capacities with some chokepoints changed (tonnes per year)."""
    changed = capacity.copy()
    for chokepoint, value in changes.items():
        changed[chokepoint] = value
    return changed


def capped_capacity(method: str, chokepoint: str, base: model.Solution, now: pd.Series, reference: pd.Series) -> float:
    """Capacity of a capped chokepoint: relative (baseline flow x observed ratio) or absolute (observed level)."""
    if method == "relative":
        return base.flows.get(chokepoint, 0.0) * now[chokepoint] / reference[chokepoint]
    if method == "absolute":
        return now[chokepoint]
    raise ValueError(f"unknown cap method {method}")


# ---------------------------------------------------------------------------
# Money of one solution
# ---------------------------------------------------------------------------
def money(network: model.Network, solution: model.Solution) -> dict:
    """The numbers every scenario reports (USD/yr and t/yr)."""
    paths, x = network.paths, solution.x
    lost = model.unserved(network, solution)
    result = {"total": solution.objective,
              "shipper": float(paths["cost"] @ x),
              "real": float(model.real_cost(paths) @ x),
              "lost_trade": float(network.pairs["penalty"] @ solution.u),
              "unserved_t": lost["tonnes"], "unserved_value": lost["value_usd"],
              "unserved_energy_t": lost["energy_tonnes"], "unserved_energy_value": lost["energy_value_usd"]}
    for canal, toll in network.tolls.items():
        result[f"toll_{canal}"] = toll * solution.flows.get(canal, 0.0)
    return result


def change_row(name: str, base: dict, scenario: dict) -> dict:
    """
    Scenario minus baseline, in bn USD per year (costs) and Mt / bn USD (unserved).
    social = real resource cost + lost trade: the cost to the world (tolls are transfers).
    """
    d = {key: scenario[key] - base[key] for key in base}
    row = {"scenario": name,
           "d_total_bn": d["total"] / 1e9, "d_shipper_bn": d["shipper"] / 1e9,
           "d_real_bn": d["real"] / 1e9, "d_lost_trade_bn": d["lost_trade"] / 1e9,
           "d_social_bn": (d["real"] + d["lost_trade"]) / 1e9}
    row.update({key.replace("toll_", "d_toll_") + "_bn": d[key] / 1e9 for key in d if key.startswith("toll_")})
    row.update({"unserved_Mt": scenario["unserved_t"] / 1e6, "unserved_value_bn": scenario["unserved_value"] / 1e9,
                "unserved_energy_Mt": scenario["unserved_energy_t"] / 1e6,
                "unserved_energy_value_bn": scenario["unserved_energy_value"] / 1e9})
    return row


# ---------------------------------------------------------------------------
# 4.1 / 4.2 Validation
# ---------------------------------------------------------------------------
def modeled_flows(solution: model.Solution, config: dict) -> pd.DataFrame:
    """Modeled tonnes per passage and group: columns all, energy, non_energy."""
    table = solution.flows_by_energy.assign(all=solution.flows)
    return pd.DataFrame({column: with_groups(table[column], config) for column in ("all", "energy", "non_energy")})


def validation_table(base, scenario, references: dict, now: pd.Series, capped: list, passages: list,
                     config: dict) -> pd.DataFrame:
    """Observed vs modeled annual tonnes and % changes at every passage and group."""
    before, after = modeled_flows(base, config), modeled_flows(scenario, config)
    table = pd.DataFrame({"passage": passages})
    table["capped_at_observed"] = table["passage"].isin(capped)
    table["observed_window_Mt"] = table["passage"].map(now) / 1e6
    for name, level in references.items():
        table[f"observed_{name}_Mt"] = table["passage"].map(level) / 1e6
        table[f"observed_change_vs_{name}_pct"] = 100 * (table["observed_window_Mt"] / table[f"observed_{name}_Mt"] - 1)
    table["modeled_base_Mt"] = table["passage"].map(before["all"]).fillna(0.0) / 1e6
    table["modeled_scenario_Mt"] = table["passage"].map(after["all"]).fillna(0.0) / 1e6
    table["modeled_change_pct"] = 100 * (table["modeled_scenario_Mt"] / table["modeled_base_Mt"] - 1)
    for column in ("energy", "non_energy"):
        b = table["passage"].map(before[column]).replace(0, np.nan)
        table[f"modeled_{column}_change_pct"] = 100 * (table["passage"].map(after[column]) / b - 1)
    for name in references:
        table[f"error_vs_{name}_pp"] = table["modeled_change_pct"] - table[f"observed_change_vs_{name}_pct"]
    return table


def fit_summary(table: pd.DataFrame, compare: list, references: list) -> dict:
    """
    Over the compared chokepoints that the scenario does NOT cap (their change is a real
    prediction): mean absolute error in percentage points and how many signs agree,
    against each reference window.
    """
    free = table[table["passage"].isin(compare) & ~table["capped_at_observed"]]
    summary = {"n": len(free)}
    for name in references:
        same = np.sign(free["modeled_change_pct"].round(1)) == np.sign(free[f"observed_change_vs_{name}_pct"].round(1))
        summary[f"mae_vs_{name}_pp"] = round(float(free[f"error_vs_{name}_pp"].abs().mean()), 1)
        summary[f"same_sign_vs_{name}"] = int(same.sum())
    return summary


def caps_for_window(config: dict, now: pd.Series, reference: pd.Series, listed: list) -> tuple:
    """
    The chokepoints capped in one validation window (human decision after Checkpoint 4b): the listed
    ones, plus every capacitated chokepoint whose observed change vs the cap reference window is larger
    than +-threshold_pct, except the compared ones (config scenarios.auto_cap.never_capped; a group
    stands for its members). Returns (all capped, the ones the rule added).
    """
    rule = config["scenarios"]["auto_cap"]
    groups = config.get("passage_groups") or {}
    never = {member for name in rule["never_capped"] for member in groups.get(name, [name])}
    change = 100 * (now / reference - 1)
    added = [c for c in config["chokepoints"]["capacitated"]
             if c not in listed and c not in never and abs(change.get(c, 0.0)) > rule["threshold_pct"]]
    return list(listed) + added, added


def run_validation(network, capacity, base, references, config, now, capped, passages, method) -> tuple:
    """Cap the given chokepoints (relative or absolute method) and solve."""
    reference = references[config["scenarios"]["cap_reference"]]
    caps = {c: capped_capacity(method, c, base, now, reference) for c in capped}
    solution = model.solve(network, with_capacities(capacity, caps))
    table = validation_table(base, solution, references, now, capped, passages, config)
    table.insert(0, "cap_method", method)
    return table, solution


# ---------------------------------------------------------------------------
# 4.3 - 4.5 Closures: value, decomposition, classification
# ---------------------------------------------------------------------------
def per_pair(network: model.Network, values: np.ndarray) -> np.ndarray:
    """Sum a per-path quantity over the paths of each pair k."""
    return np.bincount(network.paths["k"], weights=values, minlength=len(network.pairs))


def parts(network, base, scenario, config: dict) -> dict:
    """
    Split a scenario's change in social cost (bn USD/yr) into its parts (SPEC §4.3):
      (a) rerouting cost = real cost of the trade still served - what the same tonnes cost before
                           (each pair's baseline real cost per tonne x its tonnes still served)
      (b) lost trade     = penalty x newly unserved tonnes
      (c) saved          = baseline real cost of the tonnes no longer shipped (negative)
          (a) + (b) + (c) = change in real cost + change in lost trade (= d_social)
    Net lost trade = (b) + (c): the cost of losing the trade once its shipping is no longer paid.
    Substitutability index = net lost trade / d_social = 1 - (a) / d_social:
      0 = the whole cost is rerouting (fully substitutable), 1 = the whole cost is lost trade.
    The scenario is "non-substitutable" when the index > config classification.threshold (0.5).
    It is "borderline" when the index is within config classification.borderline_band (0.05 = 5
    percentage points) of the threshold, i.e. between 0.45 and 0.55.
    """
    real = model.real_cost(network.paths).to_numpy()
    served_b, served_s = per_pair(network, base.x), per_pair(network, scenario.x)
    real_b, real_s = per_pair(network, real * base.x), per_pair(network, real * scenario.x)
    unit_real = np.divide(real_b, served_b, out=np.zeros_like(real_b), where=served_b > 0)
    rerouting = (real_s - unit_real * served_s).sum() / 1e9
    lost = (network.pairs["penalty"].to_numpy() @ (scenario.u - base.u)) / 1e9
    saved = -(unit_real * (served_b - served_s)).sum() / 1e9
    index = substitutability_index(rerouting, lost + saved)
    rule = config["classification"]
    return {"rerouting_bn": rerouting, "lost_trade_value_bn": lost, "saved_shipping_bn": saved,
            "net_lost_trade_bn": lost + saved, "substitutability_index": index,
            "index_clipped": is_clipped(rerouting, lost + saved),
            "classification": classify(index, rule["threshold"]),
            "borderline": is_borderline(index, rule["threshold"], rule["borderline_band"])}


def raw_index(rerouting_bn: float, net_lost_bn: float) -> float:
    """
    Net lost trade / (rerouting + net lost trade), not clipped. Empty (NaN) unless the scenario raises
    the social cost by at least 1 million USD: the index is the share of a COST that is lost trade, so
    it means nothing for a scenario that changes nothing or makes the world better off (e.g. a policy run).
    """
    total = rerouting_bn + net_lost_bn
    return np.nan if total < 1e-3 else net_lost_bn / total


def substitutability_index(rerouting_bn: float, net_lost_bn: float) -> float:
    """
    Net lost trade / (rerouting + net lost trade), clipped to [0, 1]. Empty (NaN) when the scenario
    does not raise the social cost by at least 1 million USD (see raw_index).
    A value outside [0, 1] means that one part is negative. Tiny ones come from the solver's tolerance.
    Larger ones are real when capacity rows already bind at baseline (e.g. the Central Asian gateways,
    or the low capacity-percentile sensitivity run): a closure can free room on such a row, so that
    trade that was not shipped at baseline is now shipped (net lost trade < 0) or trade is shipped
    more cheaply (rerouting < 0). Such results are clipped and flagged (is_clipped, column index_clipped).
    """
    return float(np.clip(raw_index(rerouting_bn, net_lost_bn), 0.0, 1.0))


def is_clipped(rerouting_bn: float, net_lost_bn: float) -> bool:
    """True when the unclipped index is outside [-0.01, 1.01]: more than solver tolerance (see above)."""
    index = raw_index(rerouting_bn, net_lost_bn)
    return bool(np.isfinite(index) and not -0.01 <= index <= 1.01)


def classify(index: float, threshold: float) -> str:
    """'non-substitutable' when the lost-trade share is above the threshold, else 'substitutable'."""
    if not np.isfinite(index):
        return "n/a"
    return "non-substitutable" if index > threshold else "substitutable"


def is_borderline(index: float, threshold: float, band: float) -> bool:
    """True when the lost-trade share is within +-band of the threshold (e.g. 0.45 to 0.55): the class could flip."""
    return bool(np.isfinite(index) and abs(index - threshold) <= band + 1e-9)


def decomposition(network, base, scenario, closed: list, d_total_bn: float, config: dict) -> dict:
    """
    The parts of a closure (see parts()), plus the numbers of the Checkpoint 4b log rule, now only a
    robustness note (config classification comment):
      average shadow price = d_total / baseline tonnes through the closed chokepoint(s),
      premium = extra shipper cost of the served trade / tonnes of the closed chokepoints' trade still served,
      penalty = tonne-weighted lost-trade penalty of the trade through them at baseline;
      log rule: substitutable if the average shadow price is closer (log scale) to the premium than to the penalty.
    """
    cost = network.paths["cost"].to_numpy()
    served_b, served_s = per_pair(network, base.x), per_pair(network, scenario.x)
    ship_b, ship_s = per_pair(network, cost * base.x), per_pair(network, cost * scenario.x)
    unit_ship = np.divide(ship_b, served_b, out=np.zeros_like(ship_b), where=served_b > 0)
    penalty = network.pairs["penalty"].to_numpy()
    through = network.crosses.reindex(closed).fillna(0.0).to_numpy().max(axis=0)  # path crosses a closed one
    via_b = per_pair(network, base.x * through)
    tonnes = via_b.sum()
    still_served = np.minimum(via_b, served_s).sum()
    premium = (ship_s - unit_ship * served_s).sum() / still_served if still_served > 0 else np.nan
    average_penalty = (penalty * via_b).sum() / tonnes if tonnes > 0 else np.nan
    average_shadow = d_total_bn * 1e9 / tonnes if tonnes > 0 else np.nan
    return {**parts(network, base, scenario, config),
            "baseline_flow_Mt": tonnes / 1e6, "still_served_Mt": still_served / 1e6,
            "avg_shadow_price_usd_per_t": average_shadow, "rerouting_premium_usd_per_t": premium,
            "penalty_usd_per_t": average_penalty,
            "classification_log_rule": classify_log_rule(average_shadow, premium, average_penalty)}


def classify_log_rule(shadow: float, premium: float, penalty: float) -> str:
    """Checkpoint 4b rule: 'substitutable' if the shadow price is closer (in log terms) to the premium than to the penalty."""
    if not np.isfinite(premium) or premium <= 0:
        return "non-substitutable" if np.isfinite(penalty) else "n/a"
    if shadow <= 0:
        return "substitutable"
    return ("substitutable" if abs(np.log(shadow / premium)) < abs(np.log(shadow / penalty))
            else "non-substitutable")


def closures(network, capacity, base, base_money, groups: dict, config: dict) -> tuple:
    """Close each group of chokepoints (capacity 0). Returns (table of changes and parts, solutions)."""
    rows, solutions = [], {}
    for name, closed in groups.items():
        solution = model.solve(network, with_capacities(capacity, {c: 0.0 for c in closed}))
        solutions[name] = solution
        row = change_row(name, base_money, money(network, solution))
        row.update(decomposition(network, base, solution, closed, row["d_total_bn"], config))
        rows.append(row)
    table = pd.DataFrame(rows).sort_values("d_total_bn", ascending=False)
    table.insert(1, "rank", range(1, len(table) + 1))
    return table, solutions


def value_curves(network, capacity, base, base_money, chokepoints: list, steps: list, config: dict) -> pd.DataFrame:
    """
    Total cost while one chokepoint's capacity goes from 100% to 0% of Cap.
    The slope of the curve is the shadow price (USD per tonne of capacity).
    Each step also gets its substitutability index (empty while the step changes nothing).
    """
    rows = []
    for chokepoint in chokepoints:
        for share in steps:
            solution = model.solve(network, with_capacities(capacity, {chokepoint: capacity[chokepoint] * share}))
            split = parts(network, base, solution, config)
            rows.append({"chokepoint": chokepoint, "capacity_share": share,
                         "capacity_Mt": capacity[chokepoint] * share / 1e6,
                         "flow_Mt": solution.flows.get(chokepoint, 0.0) / 1e6,
                         "d_total_bn": (solution.objective - base_money["total"]) / 1e9,
                         "shadow_price_usd_per_t": solution.shadow_price[chokepoint],
                         "unserved_Mt": solution.u.sum() / 1e6,
                         "substitutability_index": split["substitutability_index"],
                         "index_clipped": split["index_clipped"], "borderline": split["borderline"]})
    return pd.DataFrame(rows)


def steepness(curves: pd.DataFrame) -> pd.DataFrame:
    """
    Where each curve leaves zero and gets steep: the largest capacity share at which the
    chokepoint binds (shadow price > 0), and the shadow price at 80%, 50% and 20% of Cap.
    """
    rows = []
    for chokepoint, curve in curves.groupby("chokepoint", sort=False):
        price = curve.set_index("capacity_share")["shadow_price_usd_per_t"]
        binding = price[price > 1e-6]
        rows.append({"chokepoint": chokepoint,
                     "binds_from_share": binding.index.max() if len(binding) else np.nan,
                     "price_at_80": price.get(0.8, np.nan), "price_at_50": price.get(0.5, np.nan),
                     "price_at_20": price.get(0.2, np.nan),
                     "closure_d_total_bn": curve.loc[curve["capacity_share"] == 0.0, "d_total_bn"].iloc[0]})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 4.6 Country incidence
# ---------------------------------------------------------------------------
KEYS = ["o", "d", "class", "energy", "crude"]


def pair_cost(network: model.Network, solution: model.Solution) -> np.ndarray:
    """What each k pays per year: sum over its routes of c x, plus the penalty P u."""
    shipped = per_pair(network, network.paths["cost"].to_numpy() * solution.x)
    return shipped + network.pairs["penalty"].to_numpy() * solution.u


def country_shares(network: model.Network, countries: pd.DataFrame, side: str) -> pd.DataFrame:
    """
    For every k, the share of its BACI value that each exporter (side 'iso3_o') or
    importer (side 'iso3_d') country has. Columns: k, iso3, share.
    """
    rows = countries.merge(network.pairs[KEYS + ["k"]], on=KEYS)
    value = rows.groupby(["k", side])["value_usd"].sum()
    share = value / value.groupby(level="k").transform("sum")
    return share.rename("share").reset_index().rename(columns={side: "iso3"})


def incidence(network, base, scenario, shares: dict, config: dict) -> pd.DataFrame:
    """
    Cost change of every country (USD/yr) in one scenario:
      as exporter = exporter_share x sum over k of (cost change of k x the country's export share in k),
      as importer = (1 - exporter_share) x the same with import shares,
      toll loss   = toll revenue lost by the canal's country (tolls are transfers).
    Summed over all countries this equals the change in real resource cost + lost trade.
    """
    rule = config["incidence"]
    change = pair_cost(network, scenario) - pair_cost(network, base)
    parts = {}
    for side, weight in (("exporter", rule["exporter_share"]), ("importer", 1 - rule["exporter_share"])):
        s = shares[side]
        parts[f"as_{side}_usd"] = (weight * change[s["k"]] * s["share"]).groupby(s["iso3"]).sum()
    table = pd.DataFrame(parts).fillna(0.0)
    table["toll_loss_usd"] = 0.0
    for canal, iso3 in rule["toll_country"].items():
        toll = network.tolls[canal]
        loss = toll * (base.flows.get(canal, 0.0) - scenario.flows.get(canal, 0.0))
        if iso3 not in table.index:
            table.loc[iso3] = 0.0
        table.loc[iso3, "toll_loss_usd"] += loss
    table["total_usd"] = table.sum(axis=1)
    return table


def incidence_table(network, base, solutions: dict, countries, config) -> pd.DataFrame:
    """Incidence of every scenario, with GDP, the cost as % of GDP and the rank (1 = worst hit)."""
    gdp = model.read_processed(config, "gdp.csv", keep_default_na=False).set_index("iso3")
    shares = {"exporter": country_shares(network, countries, "iso3_o"),
              "importer": country_shares(network, countries, "iso3_d")}
    frames = []
    for name, solution in solutions.items():
        table = incidence(network, base, solution, shares, config)
        table["scenario"] = name
        frames.append(table.rename_axis("iso3").reset_index())
    out = pd.concat(frames, ignore_index=True)
    out["country"] = out["iso3"].map(gdp["country"])
    out["gdp_usd"] = pd.to_numeric(out["iso3"].map(gdp["gdp_usd"]), errors="coerce")
    out["cost_pct_gdp"] = 100 * out["total_usd"] / out["gdp_usd"]
    out["rank"] = out.groupby("scenario")["cost_pct_gdp"].rank(ascending=False, method="first")
    # Central Asia and Armenia: inland nodes and land gateways since Phase 4c; still marked until Checkpoint 4c is approved.
    out["provisional"] = out["iso3"].isin(config["incidence"]["provisional"])
    columns = ["scenario", "rank", "iso3", "country", "provisional", "as_exporter_usd", "as_importer_usd",
               "toll_loss_usd", "total_usd", "gdp_usd", "cost_pct_gdp"]
    return out[columns].sort_values(["scenario", "rank"])


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def label_of(config: dict, passage: str) -> str:
    """Short display name of a passage or group."""
    names = {"suez": "Suez", "babalmandab": "Bab-el-Mandeb", "ormuz": "Hormuz", "panama": "Panama",
             "malacca": "Malacca", "gibraltar": "Gibraltar", "bosporus": "Bosporus",
             "south_africa": "Cape of Good Hope", "sunda": "Sunda + Lombok", "chili": "Cape Horn / Magellan",
             "se_asian_straits": "Southeast Asian straits"}
    return names.get(passage, passage)


def change_bars(ax, table: pd.DataFrame, compare: list, config: dict, title: str) -> None:
    """
    Three horizontal bars per chokepoint: modeled change (blue), observed change vs the
    2019-2023 mean (gray) and vs Jan-Oct 2023 (light gray, hatched).
    """
    import plotting as pl
    rows = table.set_index("passage").loc[compare]
    y = np.arange(len(rows))[::-1]
    h = 0.26
    series = [("modeled_change_pct", "Model", dict(color=pl.BLUE)),
              ("observed_change_vs_pre_crisis_pct", "Observed vs 2019-01 to 2023-10 mean", dict(color=pl.GRAY)),
              ("observed_change_vs_jan_oct_2023_pct", "Observed vs Jan-Oct 2023",
               dict(color="#dcdcdc", edgecolor=pl.GRAY, hatch="////", linewidth=0))]
    span = max(rows[[s[0] for s in series]].abs().max().max(), 10)
    for i, (column, label, style) in enumerate(series):
        offset = h * (1 - i)
        ax.barh(y + offset, rows[column], h, label=label, **style)
        for yy, value in zip(y, rows[column]):
            ax.text(value + (0.02 * span if value >= 0 else -0.02 * span), yy + offset, f"{value:+.0f}%",
                    va="center", ha="left" if value >= 0 else "right", fontsize=7, color=pl.INK)
    ax.set_yticks(y, [label_of(config, p) + (" (capped)" if r["capped_at_observed"] else "")
                      for p, r in rows.iterrows()])
    ax.axvline(0, color=pl.AXIS, lw=1)
    ax.set_xlim(-1.35 * span, 1.35 * span)
    pl.finish(ax, title, "Change in annual tonnes (%)")
    ax.grid(axis="y", visible=False)


def below_legend(ax) -> None:
    """Legend in one row under the x-axis label, where it cannot cover a bar or a number."""
    import plotting as pl
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, fontsize=7,
              frameon=False, labelcolor=pl.INK_2)


def plot_validation_a(table: pd.DataFrame, compare: list, config: dict, path: Path) -> None:
    """Bar chart 'model vs reality' for the Red Sea crisis (SPEC §4.1), relative caps."""
    import plotting as pl
    fig, ax = pl.style(7.2, 4.4)
    capped = " and ".join(label_of(config, c) for c in table.loc[table["capped_at_observed"], "passage"])
    change_bars(ax, table, compare, config,
                "Red Sea crisis, 2024: modeled vs observed change in annual tonnes\n"
                f"Model: {capped} capped at their observed 2024 change (relative caps)")
    below_legend(ax)
    pl.save(fig, path)


def plot_validation_b(tables: list, names: list, compare: list, config: dict, path: Path) -> None:
    """Two panels, one per 2026 stage (SPEC §4.2), relative caps."""
    import plotting as pl
    fig, axes = pl.style(7.2, 8.0)
    fig.delaxes(axes)
    for i, (table, name) in enumerate(zip(tables, names)):
        ax = fig.add_subplot(2, 1, i + 1)
        capped = " + ".join(label_of(config, c) for c in table.loc[table["capped_at_observed"], "passage"])
        change_bars(ax, table, compare, config, f"2026, {name}: {capped} capped at their observed change")
        if i == 1:
            below_legend(ax)
    fig.tight_layout()
    pl.save(fig, path)


def plot_value_curves(curves: pd.DataFrame, config: dict, path: Path) -> None:
    """Total cost increase as one chokepoint's capacity falls (SPEC §4.4)."""
    import plotting as pl
    fig, ax = pl.style(7.2, 4.6)
    order = config["chokepoints"]["capacitated"]  # fixed colour per chokepoint, never by rank
    for colour, chokepoint in zip(pl.CATEGORICAL, order):
        curve = curves[curves["chokepoint"] == chokepoint].sort_values("capacity_share")
        ax.plot(100 * curve["capacity_share"], curve["d_total_bn"], color=colour, lw=2,
                marker="o", markersize=4, label=label_of(config, chokepoint))
    ax.set_xlim(102, -2)  # read left to right: capacity falls from 100% to 0%
    pl.finish(ax, "Value curves: extra cost per year as one chokepoint loses capacity",
              "Capacity left (% of pre-crisis 99th-percentile capacity)", "Extra total cost (bn USD per year)")
    handles, labels = ax.get_legend_handles_labels()
    end = curves[curves["capacity_share"] == 0.0].set_index("chokepoint")["d_total_bn"]
    ranked = sorted(zip(handles, labels, order), key=lambda h: -end[h[2]])
    ax.legend([h for h, _, _ in ranked], [f"{lab} ({end[c]:,.0f} bn at 0%)" for _, lab, c in ranked],
              loc="upper left", fontsize=8, frameon=False, labelcolor=pl.INK_2)
    pl.save(fig, path)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def show(title: str, table: pd.DataFrame, digits: int = 2) -> None:
    """Print a table under a title."""
    print(f"\n{title}")
    print(table.round(digits).to_string(index=False))


VALIDATION_COLUMNS = ["cap_method", "passage", "capped_at_observed", "observed_change_vs_pre_crisis_pct",
                      "observed_change_vs_jan_oct_2023_pct", "modeled_base_Mt", "modeled_scenario_Mt",
                      "modeled_change_pct", "modeled_energy_change_pct", "error_vs_pre_crisis_pp",
                      "error_vs_jan_oct_2023_pp"]


def validate(network, capacity, base, base_money, references, config, window, listed, passages, compare, title):
    """Run one validation with every cap method; print it; return (tables, cost rows, primary table)."""
    now = observed_level(config, *window)
    capped, added = caps_for_window(config, now, references[config["scenarios"]["cap_reference"]], listed)
    threshold = config["scenarios"]["auto_cap"]["threshold_pct"]
    print(f"\n{title}: capped {', '.join(capped)}; added by the +-{threshold}% rule: {', '.join(added) or 'none'}")
    tables, costs = [], []
    for method in config["scenarios"]["cap_methods"]:
        table, solution = run_validation(network, capacity, base, references, config, now, capped,
                                         passages, method)
        tables.append(table)
        costs.append({"cap_method": method, **change_row(title, base_money, money(network, solution)),
                      **parts(network, base, solution, config)})
        show(f"{title} - {method} caps (primary)" if method == "relative" else f"{title} - {method} caps (robustness)",
             table[VALIDATION_COLUMNS], 1)
        print("  fit on the compared, uncapped chokepoints:", fit_summary(table, compare, list(references)))
    return tables, costs, tables[0]


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = model.load_yaml("config.yaml")
    spec = config["scenarios"]
    network, capacity, _, calibration = model.baseline(config)
    base = model.solve(network, capacity)
    base_money = money(network, base)
    references = reference_levels(config)
    singles = list(model.individual_rows(model.fit_table(base, references["pre_crisis"], config))["passage"])
    passages = singles + list(config.get("passage_groups") or {})
    chokepoints = config["chokepoints"]["capacitated"]
    print("=" * 70)
    print("PHASE 4 - validation and scenarios")
    print("=" * 70)
    print(f"Baseline: s = {calibration['s']:.4f}, Panama friction = {calibration['friction']:.2f} USD/t, "
          f"total cost {base_money['total'] / 1e9:,.2f} bn USD/yr")
    print("Pipelines at baseline (crude oil only; Mt/yr): " + ", ".join(
        f"{g}: {base.flows.get(g, 0.0) / 1e6:,.1f} of {capacity[g] / 1e6:,.1f} "
        f"(spare {(capacity[g] - base.flows.get(g, 0.0)) / 1e6:,.1f})"
        for g in model.pipeline_limits(capacity).index))

    # 4.1 Validation A
    red = spec["validation_red_sea"]
    tables_a, costs_a, primary_a = validate(network, capacity, base, base_money, references, config, red["window"],
                                            red["capped_at_observed"], passages, red["compare"],
                                            "4.1 Validation A - Red Sea crisis 2024")
    pd.concat(tables_a).to_csv(TABLES / "validation_redsea.csv", index=False)
    pd.DataFrame(costs_a).to_csv(TABLES / "validation_redsea_costs.csv", index=False)
    show("  cost change (bn USD/yr):", pd.DataFrame(costs_a))
    plot_validation_a(primary_a, red["compare"], config, FIGURES / "validation_redsea.png")

    # 4.2 Validation B
    tables_b, costs_b, primaries_b, names_b = [], [], [], []
    for stage in spec["validation_2026"]["stages"]:
        tables, costs, primary = validate(network, capacity, base, base_money, references, config, stage["window"],
                                          stage["capped_at_observed"], passages, spec["validation_2026"]["compare"],
                                          f"4.2 Validation B - {stage['name']} ({stage['window'][0]} to "
                                          f"{stage['window'][1]})")
        for table in tables:
            table.insert(0, "stage", stage["name"])
            tables_b.append(table)
        costs_b += [{"stage": stage["name"], **row} for row in costs]
        primaries_b.append(primary)
        names_b.append(f"stage {len(names_b) + 1} ({stage['window'][0]} to {stage['window'][1]})")
    pd.concat(tables_b).to_csv(TABLES / "validation_2026.csv", index=False)
    costs_b = pd.DataFrame(costs_b).drop(columns="scenario")
    costs_b.to_csv(TABLES / "validation_2026_costs.csv", index=False)
    show("  2026 stages - cost change and unserved trade (bn USD/yr, Mt):", costs_b)
    plot_validation_b(primaries_b, names_b, spec["validation_2026"]["compare"], config, FIGURES / "validation_2026.png")

    # 4.3 Closure value (with decomposition and classification) and 4.5 combined scenarios
    groups = {label_of(config, c): [c] for c in chokepoints}
    closure, closed = closures(network, capacity, base, base_money, groups, config)
    closure.to_csv(TABLES / "closure_value.csv", index=False)
    columns = ["scenario", "rank", "d_total_bn", "d_social_bn", "rerouting_bn", "lost_trade_value_bn",
               "saved_shipping_bn", "net_lost_trade_bn", "substitutability_index", "index_clipped", "classification",
               "borderline", "unserved_Mt", "baseline_flow_Mt", "still_served_Mt", "avg_shadow_price_usd_per_t",
               "rerouting_premium_usd_per_t", "penalty_usd_per_t", "classification_log_rule"]
    show("4.3 Closure value (capacity 0, one at a time), ranked by change in total cost; "
         "d_social = rerouting + net lost trade; index = net lost trade / d_social:", closure[columns])
    combined, closed_combined = closures(network, capacity, base, base_money, spec["combined"], config)
    combined.to_csv(TABLES / "combined_scenarios.csv", index=False)
    show("4.5 Combined scenarios:", combined[columns])
    flows = pd.DataFrame({name: solution.flows.reindex(model.pipeline_limits(capacity).index).fillna(0.0) / 1e6
                          for name, solution in {**closed, **closed_combined}.items()}).T
    show("Pipeline use in each closure (Mt/yr; capacity "
         + ", ".join(f"{g} {v / 1e6:,.1f}" for g, v in model.pipeline_limits(capacity).items()) + "):",
         flows.rename_axis("scenario").reset_index(), 1)

    # 4.4 Value curves
    curves = value_curves(network, capacity, base, base_money, chokepoints, spec["value_curve_steps"], config)
    curves.to_csv(TABLES / "value_curves.csv", index=False)
    steep = steepness(curves)
    steep.to_csv(TABLES / "value_curves_steepness.csv", index=False)
    show("4.4 Value curves - where they leave zero and their slope (shadow price, USD/t):", steep)
    plot_value_curves(curves, config, FIGURES / "value_curves.png")

    # 4.6 Incidence (all closure and combined scenarios). Column `provisional` = country listed in config
    # incidence.provisional (empty since the Checkpoint 4c review: Central Asia and Armenia are final).
    countries = model.read_processed(config, "demand_countries.csv", keep_default_na=False)
    table_i = incidence_table(network, base, {**closed, **closed_combined}, countries, config)
    table_i.to_csv(TABLES / "incidence.csv", index=False)
    for name in ["Hormuz", "Hormuz + Bab-el-Mandeb", "Suez + Panama", "Malacca alone"]:
        part = table_i[table_i["scenario"] == name]
        show(f"4.6 Incidence - {name}: top 10 by cost / GDP (USD/yr):",
             part.head(10)[["rank", "iso3", "country", "total_usd", "cost_pct_gdp"]], 3)
    check = table_i.groupby("scenario")["total_usd"].sum() / 1e9
    social = pd.concat([closure, combined]).set_index("scenario")["d_social_bn"]
    print("\nCheck: sum over countries = change in real cost + lost trade (bn USD):")
    print(pd.DataFrame({"countries": check, "social": social.reindex(check.index)}).round(3).to_string())
    print(f"\nWrote tables to {TABLES} and figures to {FIGURES}")


if __name__ == "__main__":
    main()
