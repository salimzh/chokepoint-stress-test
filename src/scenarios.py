"""
Phase 4: validation and scenarios (SPEC.md §4.1-4.6).

Every scenario starts from the calibrated baseline (model.baseline) and
changes only chokepoint capacities. The LP then finds the cheapest new plan.

    validation A (4.1)  Bab-el-Mandeb and Panama at their observed 2024 level
    validation B (4.2)  Hormuz at its observed level after 2026-03-02, then
                        Hormuz + Bab-el-Mandeb after 2026-07-20
    closure value (4.3) one capacitated chokepoint at a time set to 0
    value curves (4.4)  one chokepoint's capacity from 100% to 0% in 10% steps
    combined (4.5)      several chokepoints closed together
    incidence (4.6)     each pair's cost change shared out to its countries

"Observed level" of a chokepoint in a window = mean daily PortWatch tonnes in
the window x 365. Observed % change = level in the window / pre-crisis level - 1.
Modeled % change = scenario flow / baseline flow - 1. The validations use no
number fitted to 2024 or 2026: only the baseline was calibrated (s and the
Panama friction), so they are out-of-sample tests.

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
# One scenario
# ---------------------------------------------------------------------------
def observed_level(config: dict, start: str, end: str) -> pd.Series:
    """Observed tonnes per year at every passage in a window (mean daily tonnes x 365)."""
    return model.observed_annual(model.daily_tonnes(config, start, end), config)


def with_capacities(capacity: pd.Series, changes: dict) -> pd.Series:
    """A copy of the capacities with some chokepoints changed (tonnes per year)."""
    changed = capacity.copy()
    for chokepoint, value in changes.items():
        changed[chokepoint] = value
    return changed


def money(network: model.Network, solution: model.Solution) -> dict:
    """The numbers every scenario reports (USD/yr and t/yr)."""
    paths, x = network.paths, solution.x
    lost = model.unserved(network, solution)
    result = {"total": solution.objective,
              "shipper": float(paths["cost"] @ x),
              "real": float((paths["shipping"] + paths["holding"] + paths["friction"]) @ x),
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
def validation_table(base: model.Solution, scenario: model.Solution, observed_pre: pd.Series,
                     observed_now: pd.Series, capped: list, passages: list) -> pd.DataFrame:
    """Observed vs modeled annual tonnes and % changes at every passage."""
    table = pd.DataFrame({"passage": passages})
    table["capped_at_observed"] = table["passage"].isin(capped)
    table["observed_pre_Mt"] = table["passage"].map(observed_pre) / 1e6
    table["observed_window_Mt"] = table["passage"].map(observed_now) / 1e6
    table["observed_change_pct"] = 100 * (table["observed_window_Mt"] / table["observed_pre_Mt"] - 1)
    table["modeled_base_Mt"] = table["passage"].map(base.flows).fillna(0.0) / 1e6
    table["modeled_scenario_Mt"] = table["passage"].map(scenario.flows).fillna(0.0) / 1e6
    table["modeled_change_pct"] = 100 * (table["modeled_scenario_Mt"] / table["modeled_base_Mt"] - 1)
    for column, flows in (("energy", "flows_by_energy"), ("non_energy", "flows_by_energy")):
        before = getattr(base, flows)[column].reindex(passages).fillna(0.0)
        after = getattr(scenario, flows)[column].reindex(passages).fillna(0.0)
        table[f"modeled_{column}_change_pct"] = (100 * (after / before.replace(0, np.nan) - 1)).to_numpy()
    table["error_pp"] = table["modeled_change_pct"] - table["observed_change_pct"]
    return table


def fit_summary(table: pd.DataFrame, compare: list) -> dict:
    """
    Over the compared chokepoints that the scenario does NOT cap (their change is a real
    prediction): mean absolute error in percentage points and how many signs agree.
    """
    free = table[table["passage"].isin(compare) & ~table["capped_at_observed"]]
    same_sign = (np.sign(free["modeled_change_pct"].round(1)) == np.sign(free["observed_change_pct"].round(1)))
    return {"n": len(free), "mae_pp": free["error_pp"].abs().mean(), "same_sign": int(same_sign.sum())}


def run_validation(network, capacity, base, observed_pre, config, window, capped, passages) -> tuple:
    """Cap the listed chokepoints at their observed level in the window and solve."""
    observed_now = observed_level(config, *window)
    solution = model.solve(network, with_capacities(capacity, {c: observed_now[c] for c in capped}))
    return validation_table(base, solution, observed_pre, observed_now, capped, passages), solution


# ---------------------------------------------------------------------------
# 4.3 - 4.5 Closures and value curves
# ---------------------------------------------------------------------------
def closures(network, capacity, base_money, groups: dict) -> tuple:
    """Close each group of chokepoints (capacity 0). Returns (table of changes, solutions)."""
    rows, solutions = [], {}
    for name, closed in groups.items():
        solution = model.solve(network, with_capacities(capacity, {c: 0.0 for c in closed}))
        solutions[name] = solution
        rows.append(change_row(name, base_money, money(network, solution)))
    table = pd.DataFrame(rows).sort_values("d_total_bn", ascending=False)
    table.insert(1, "rank", range(1, len(table) + 1))
    return table, solutions


def value_curves(network, capacity, base_money, steps: list) -> pd.DataFrame:
    """
    Total cost while one chokepoint's capacity goes from 100% to 0% of Cap.
    The slope of the curve is the shadow price (USD per tonne of capacity).
    """
    rows = []
    for chokepoint in capacity.index:
        for share in steps:
            solution = model.solve(network, with_capacities(capacity, {chokepoint: capacity[chokepoint] * share}))
            rows.append({"chokepoint": chokepoint, "capacity_share": share,
                         "capacity_Mt": capacity[chokepoint] * share / 1e6,
                         "flow_Mt": solution.flows.get(chokepoint, 0.0) / 1e6,
                         "d_total_bn": (solution.objective - base_money["total"]) / 1e9,
                         "shadow_price_usd_per_t": solution.shadow_price[chokepoint],
                         "unserved_Mt": solution.u.sum() / 1e6})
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
KEYS = ["o", "d", "class", "energy"]


def pair_cost(network: model.Network, solution: model.Solution) -> np.ndarray:
    """What each k pays per year: sum over its routes of c x, plus the penalty P u."""
    per_path = network.paths["cost"].to_numpy() * solution.x
    shipped = np.bincount(network.paths["k"], weights=per_path, minlength=len(network.pairs))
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
    out["gdp_usd"] = out["iso3"].map(gdp["gdp_usd"])
    out["cost_pct_gdp"] = 100 * out["total_usd"] / out["gdp_usd"]
    out["central_asia"] = out["iso3"].isin(config["incidence"]["central_asia"])
    out["rank"] = out.groupby("scenario")["cost_pct_gdp"].rank(ascending=False, method="first")
    columns = ["scenario", "rank", "iso3", "country", "central_asia", "as_exporter_usd", "as_importer_usd",
               "toll_loss_usd", "total_usd", "gdp_usd", "cost_pct_gdp"]
    return out[columns].sort_values(["scenario", "rank"])


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def label_of(config: dict, passage: str) -> str:
    """Short display name of a passage."""
    names = {"suez": "Suez", "babalmandab": "Bab-el-Mandeb", "ormuz": "Hormuz", "panama": "Panama",
             "malacca": "Malacca", "gibraltar": "Gibraltar", "bosporus": "Bosporus",
             "south_africa": "Cape of Good Hope", "sunda": "Sunda + Lombok", "chili": "Cape Horn / Magellan"}
    return names.get(passage, passage)


def change_bars(ax, table: pd.DataFrame, compare: list, config: dict, title: str) -> None:
    """Paired horizontal bars: modeled (blue) and observed (gray) % change per chokepoint."""
    import plotting as pl
    rows = table.set_index("passage").loc[compare]
    y = np.arange(len(rows))[::-1]
    height = 0.36
    ax.barh(y + height / 2, rows["modeled_change_pct"], height, color=pl.BLUE, label="Model")
    ax.barh(y - height / 2, rows["observed_change_pct"], height, color=pl.GRAY, label="Observed (PortWatch)")
    span = max(rows[["modeled_change_pct", "observed_change_pct"]].abs().max().max(), 10)
    for yy, (_, r) in zip(y, rows.iterrows()):
        for value, offset in ((r["modeled_change_pct"], height / 2), (r["observed_change_pct"], -height / 2)):
            ax.text(value + (0.02 * span if value >= 0 else -0.02 * span), yy + offset, f"{value:+.0f}%",
                    va="center", ha="left" if value >= 0 else "right", fontsize=8, color=pl.INK)
    ax.set_yticks(y, [label_of(config, p) + (" (capped at observed)" if r["capped_at_observed"] else "")
                      for p, r in rows.iterrows()])
    ax.axvline(0, color=pl.AXIS, lw=1)
    ax.set_xlim(-1.35 * span, 1.35 * span)
    pl.finish(ax, title, "Change in annual tonnes vs pre-crisis (%)")
    ax.grid(axis="y", visible=False)


def plot_validation_a(table: pd.DataFrame, compare: list, config: dict, path: Path) -> None:
    """Bar chart 'model vs reality' for the Red Sea crisis (SPEC §4.1)."""
    import plotting as pl
    fig, ax = pl.style(7.2, 3.6)
    change_bars(ax, table, compare, config,
                "Red Sea crisis, 2024: modeled vs observed change in annual tonnes\n"
                "Model: Bab-el-Mandeb and Panama capped at their observed 2024 level")
    ax.legend(loc="lower right", fontsize=8, frameon=False, labelcolor=pl.INK_2)
    pl.save(fig, path)


def plot_validation_b(tables: list, names: list, compare: list, config: dict, path: Path) -> None:
    """Two panels, one per 2026 stage (SPEC §4.2)."""
    import plotting as pl
    fig, axes = pl.style(7.2, 6.4)
    fig.delaxes(axes)
    for i, (table, name) in enumerate(zip(tables, names)):
        ax = fig.add_subplot(2, 1, i + 1)
        change_bars(ax, table, compare, config, f"2026, stage {i + 1}: {name} capped at observed level")
        if i == 0:
            ax.legend(loc="lower right", fontsize=8, frameon=False, labelcolor=pl.INK_2)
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


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = model.load_yaml("config.yaml")
    spec = config["scenarios"]
    network, capacity, observed_pre, calibration = model.baseline(config)
    base = model.solve(network, capacity)
    base_money = money(network, base)
    passages = list(model.fit_table(base, observed_pre, config)["passage"])
    print("=" * 70)
    print("CHECKPOINT 4 - validation and scenarios")
    print("=" * 70)
    print(f"Baseline: s = {calibration['s']:.4f}, Panama friction = {calibration['friction']:.2f} USD/t, "
          f"total cost {base_money['total'] / 1e9:,.2f} bn USD/yr")

    # 4.1 Validation A
    red = spec["validation_red_sea"]
    table_a, solution_a = run_validation(network, capacity, base, observed_pre, config, red["window"],
                                         red["capped_at_observed"], passages)
    table_a.to_csv(TABLES / "validation_redsea.csv", index=False)
    show("4.1 Validation A - Red Sea crisis 2024 (Bab-el-Mandeb + Panama capped at observed 2024 level):",
         table_a, 1)
    print("  fit on the compared, uncapped chokepoints:", fit_summary(table_a, red["compare"]))
    print("  fit on all uncapped chokepoints:", fit_summary(table_a, passages))
    print("  cost change:", {k: round(v, 2) for k, v in change_row("A", base_money, money(network, solution_a)).items()
                             if k != "scenario"})
    plot_validation_a(table_a, red["compare"], config, FIGURES / "validation_redsea.png")

    # 4.2 Validation B
    stages, tables_b, names_b, rows_b = spec["validation_2026"]["stages"], [], [], []
    for stage in stages:
        table, solution = run_validation(network, capacity, base, observed_pre, config, stage["window"],
                                         stage["capped_at_observed"], passages)
        table.insert(0, "stage", stage["name"])
        tables_b.append(table)
        names_b.append(stage["name"])
        rows_b.append(change_row(stage["name"], base_money, money(network, solution)))
        show(f"4.2 Validation B - {stage['name']} ({stage['window'][0]} to {stage['window'][1]}):", table, 1)
        print("  fit on the compared, uncapped chokepoints:",
              fit_summary(table, spec["validation_2026"]["compare"]))
    pd.concat(tables_b).to_csv(TABLES / "validation_2026.csv", index=False)
    costs_b = pd.DataFrame(rows_b)
    costs_b.to_csv(TABLES / "validation_2026_costs.csv", index=False)
    show("  2026 stages - cost change and unserved trade (bn USD/yr, Mt):", costs_b)
    plot_validation_b(tables_b, names_b, spec["validation_2026"]["compare"], config, FIGURES / "validation_2026.png")

    # 4.3 Closure value and 4.5 combined scenarios
    singles = {label_of(config, c): [c] for c in capacity.index}
    closure, closed = closures(network, capacity, base_money, singles)
    closure.to_csv(TABLES / "closure_value.csv", index=False)
    show("4.3 Closure value (capacity 0, one at a time), ranked by change in total cost:", closure)
    combined, closed_combined = closures(network, capacity, base_money, spec["combined"])
    combined.to_csv(TABLES / "combined_scenarios.csv", index=False)
    show("4.5 Combined scenarios:", combined)

    # 4.4 Value curves
    curves = value_curves(network, capacity, base_money, spec["value_curve_steps"])
    curves.to_csv(TABLES / "value_curves.csv", index=False)
    steep = steepness(curves)
    steep.to_csv(TABLES / "value_curves_steepness.csv", index=False)
    show("4.4 Value curves - where they leave zero and their slope (shadow price, USD/t):", steep)
    plot_value_curves(curves, config, FIGURES / "value_curves.png")

    # 4.6 Incidence (all closure and combined scenarios)
    countries = model.read_processed(config, "demand_countries.csv", keep_default_na=False)
    table_i = incidence_table(network, base, {**closed, **closed_combined}, countries, config)
    table_i.to_csv(TABLES / "incidence.csv", index=False)
    for name in ["Hormuz", "Hormuz + Bab-el-Mandeb", "Suez + Panama", "Malacca alone"]:
        part = table_i[table_i["scenario"] == name]
        show(f"4.6 Incidence - {name}: top 10 by cost / GDP (USD/yr):",
             part.head(10)[["rank", "iso3", "country", "total_usd", "cost_pct_gdp"]], 3)
        asia = part[part["central_asia"]][["rank", "iso3", "country", "total_usd", "cost_pct_gdp"]]
        show(f"   Central Asia ({name}):", asia, 3)
    check = table_i.groupby("scenario")["total_usd"].sum() / 1e9
    social = pd.concat([closure, combined]).set_index("scenario")["d_social_bn"]
    print("\nCheck: sum over countries = change in real cost + lost trade (bn USD):")
    print(pd.DataFrame({"countries": check, "social": social.reindex(check.index)}).round(3).to_string())
    print(f"\nWrote tables to {TABLES} and figures to {FIGURES}")


if __name__ == "__main__":
    main()
