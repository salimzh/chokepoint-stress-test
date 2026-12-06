"""
Phase 4c: Central Asia's land gateways under stress (SPEC.md Phase 4c;
docs/central_asia_gateways.md = "the gateways doc", §2.5 - 2.7).

Each Central Asian country (and Armenia) is an inland node, e.g. INL_KAZ, that reaches
the sea through land gateways (src/gateways.py). This script starts from the calibrated
baseline (model.baseline) and runs the scenarios of the gateways doc §2.5
(config central_asia.scenarios):

    S1 baseline           2025 capacities
    S2 Bosporus closed    capacity 0 (now Central Asia can use other gateways)
    S3 Russian rail       dry bulk on the Russian rail gateways limited to 3% of their capacity (-97%)
    S4 Hormuz closed      the Iranian gateway (Bandar Abbas) should then be cut for every
                          destination outside the Gulf, because its sea legs cross Hormuz: checked
    S5 combined 2026      Hormuz, Bab-el-Mandeb (and the Bosporus) capped at their observed 2026 levels,
                          exactly as in validation B, stage 2 (relative caps, +-20% rule)
                          + the Russian rail restriction
    S5-full               Hormuz and Bab-el-Mandeb fully closed, Bosporus open, + the Russian rail restriction
                          (not the worst case for Central Asia: S5 caps the Bosporus too)
    S6 policy             Middle Corridor 10 Mt and Kazakh BTC oil 7 Mt; S1 - S5-full again
                          (S6.1 - S6.5-full)

Every change is measured against S1 (current capacities). What the policy saves in a
scenario = cost of S2..S5-full - cost of S6.2..S6.5-full.

BTC as insurance: Kazakhstan ships some oil through BTC (Baku-Tbilisi-Ceyhan) although it
costs more than CPC, to diversify its routes. The shadow price of the BTC row when the
Bosporus is closed (S2) is what one more tonne of BTC capacity would save then: the value
of that insurance (human decision at the Checkpoint 4c review).

For each scenario we report:
  - the cost of every Central Asian country (USD/yr and % of GDP), split as in SPEC §4.3
    (docs/model.md §1), pair by pair:
        rerouting      = cost of the tonnes still shipped - what the same tonnes cost at S1
        lost trade     = penalty x tonnes no longer shipped
        saved shipping = what those tonnes cost to ship at S1, no longer paid (negative)
        net lost trade = lost trade + saved shipping;   total = rerouting + net lost trade
    Each pair's parts are shared 50/50 between its exporter and importer countries, by BACI
    value (SPEC §4.6). The costs are shipper costs (tolls included), as in incidence.csv, so the
    totals are the same numbers as there.
  - the tonnes through every gateway (exports and imports, by class)
  - the shadow price of every gateway capacity row (USD per tonne of yearly capacity)
  - the binding gateway of each country (see binding_gateways())
Then: the validation of the baseline gateway flows against the observed 2025 volumes
(gateways doc §2.6) and a sensitivity analysis (gateways doc §2.4, §3.1, §3.3, §4).

Run from the project folder:   python src/central_asia.py            (everything)
                                python src/central_asia.py --quick    (no sensitivity runs)
"""

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

import gateways
import model
import scenarios
import sensitivity

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES = PROJECT_ROOT / "outputs" / "tables"
TINY = 1e-9


# ---------------------------------------------------------------------------
# Scenarios
# ---------------------------------------------------------------------------
def observed_caps(config: dict, base: model.Solution, stage_name: str) -> dict:
    """
    The caps of one validation-B stage (scenarios.validation_2026), computed exactly as there:
    relative method (baseline flow x observed 2026 level / pre-crisis level) and the +-20% rule.
    Returns {chokepoint: capacity in t/yr}.
    """
    spec = config["scenarios"]
    stage = next(s for s in spec["validation_2026"]["stages"] if s["name"] == stage_name)
    now = scenarios.observed_level(config, *stage["window"])
    reference = scenarios.reference_levels(config)[spec["cap_reference"]]
    capped, _ = scenarios.caps_for_window(config, now, reference, stage["capped_at_observed"])
    return {c: scenarios.capped_capacity("relative", c, base, now, reference) for c in capped}


def scenario_capacity(capacity: pd.Series, spec: dict, config: dict, base: model.Solution) -> pd.Series:
    """
    The capacities of one scenario: closed chokepoints at 0, chokepoints capped at their observed
    2026 levels (S5, caps from the S1 flows `base`), plus the Russian rail row if restricted.
    """
    changes = {c: 0.0 for c in spec["closed"]}
    if spec.get("observed_2026"):
        changes.update(observed_caps(config, base, spec["observed_2026"]))
    changed = scenarios.with_capacities(capacity, changes)
    return gateways.restricted(changed, config) if spec["restricted"] else changed


def policy_capacity(capacity: pd.Series, config: dict) -> pd.Series:
    """The capacities with the policy targets (Middle Corridor 10 Mt, Kazakh BTC 7 Mt)."""
    return scenarios.with_capacities(capacity, {group: mt * 1e6
                                                for group, mt in config["central_asia"]["policy_mt"].items()})


def run_scenarios(network: model.Network, capacity: pd.Series, config: dict) -> dict:
    """Solve S1 - S5-full and the policy runs S6.1 - S6.5-full. Returns {label: solution}, in order."""
    base = model.solve(network, capacity)      # S1: the flows the S5 caps are computed from
    solutions = {}
    for policy in (False, True):
        start = policy_capacity(capacity, config) if policy else capacity
        for spec in config["central_asia"]["scenarios"]:
            number = spec["id"][1:]            # "S5-full" -> "5-full"
            label = f"S6.{number} policy + {spec['name']}" if policy else f"{spec['id']} {spec['name']}"
            solutions[label] = model.solve(network, scenario_capacity(start, spec, config, base))
    return solutions


def s5_caps(network: model.Network, capacity: pd.Series, config: dict) -> pd.DataFrame:
    """The capacities used in S5 (observed 2026 caps) next to the uncapped ones, Mt/yr."""
    base = model.solve(network, capacity)
    rows = []
    for spec in config["central_asia"]["scenarios"]:
        if spec.get("observed_2026"):
            for chokepoint, cap in observed_caps(config, base, spec["observed_2026"]).items():
                rows.append({"scenario": spec["id"], "chokepoint": chokepoint,
                             "baseline_flow_Mt": base.flows.get(chokepoint, 0.0) / 1e6,
                             "capacity_Mt": capacity[chokepoint] / 1e6, "cap_Mt": cap / 1e6,
                             "cap_vs_baseline_flow_pct": 100 * (cap / base.flows.get(chokepoint, np.nan) - 1)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Who carries the cost
# ---------------------------------------------------------------------------
def pair_parts(network: model.Network, base: model.Solution, scenario: model.Solution) -> pd.DataFrame:
    """
    The parts of every pair k's cost change (USD/yr), with shipper costs (tolls included):
      rerouting      = cost of the tonnes still shipped - (S1 cost per tonne of k) x those tonnes
      lost_trade     = penalty x (unserved in the scenario - unserved at S1)
      saved_shipping = - (S1 cost per tonne of k) x (tonnes shipped at S1 - tonnes shipped now)
    The three add up to the change in what k pays (scenarios.pair_cost).
    """
    cost = network.paths["cost"].to_numpy()
    served_b, served_s = scenarios.per_pair(network, base.x), scenarios.per_pair(network, scenario.x)
    paid_b, paid_s = scenarios.per_pair(network, cost * base.x), scenarios.per_pair(network, cost * scenario.x)
    unit = np.divide(paid_b, served_b, out=np.zeros_like(paid_b), where=served_b > 0)
    return pd.DataFrame({"rerouting_usd": paid_s - unit * served_s,
                         "lost_trade_usd": network.pairs["penalty"].to_numpy() * (scenario.u - base.u),
                         "saved_shipping_usd": -unit * (served_b - served_s)})


def country_parts(parts: pd.DataFrame, shares: dict, config: dict) -> pd.DataFrame:
    """Share every pair's parts out to its countries: exporter_share to exporters, the rest to importers."""
    weight = config["incidence"]["exporter_share"]
    frames = []
    for side, w in (("exporter", weight), ("importer", 1 - weight)):
        s = shares[side]
        values = parts.iloc[s["k"].to_numpy()].reset_index(drop=True).mul(w * s["share"].to_numpy(), axis=0)
        frames.append(values.assign(iso3=s["iso3"].to_numpy()))
    return pd.concat(frames).groupby("iso3").sum()


def node_tonnes(network: model.Network, values: np.ndarray, config: dict) -> pd.Series:
    """Sum a per-pair quantity over the pairs of each inland node (iso3 index)."""
    nodes = config["central_asia"]["inland_nodes"]
    node = gateways.node_of(network.pairs, set(nodes.values()))
    by_node = pd.Series(values, index=network.pairs.index).groupby(node.to_numpy()).sum()
    return pd.Series({iso3: by_node.get(name, 0.0) for iso3, name in nodes.items()})


def ca_incidence(network, base, solutions: dict, countries: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Cost of every Central Asian country and Armenia in every scenario (USD/yr, % of GDP)."""
    gdp = model.read_processed(config, "gdp.csv", keep_default_na=False).set_index("iso3")
    shares = {"exporter": scenarios.country_shares(network, countries, "iso3_o"),
              "importer": scenarios.country_shares(network, countries, "iso3_d")}
    ca5 = config["incidence"]["central_asia"]
    listed = list(config["central_asia"]["inland_nodes"])
    value = network.pairs["value_per_tonne_usd"].to_numpy()
    frames = []
    for label, solution in solutions.items():
        table = country_parts(pair_parts(network, base, solution), shares, config).reindex(listed).fillna(0.0)
        lost = solution.u - base.u
        table["unserved_Mt"] = node_tonnes(network, lost, config) / 1e6
        table["unserved_value_usd"] = node_tonnes(network, value * lost, config)
        table["gdp_usd"] = pd.to_numeric(gdp["gdp_usd"].reindex(listed), errors="coerce")
        table.loc["CA5"] = table.loc[ca5].sum()  # the five Central Asian countries (not Armenia)
        frames.append(table.rename_axis("iso3").reset_index().assign(scenario=label))
    out = pd.concat(frames, ignore_index=True)
    out["net_lost_trade_usd"] = out["lost_trade_usd"] + out["saved_shipping_usd"]
    out["total_usd"] = out["rerouting_usd"] + out["net_lost_trade_usd"]
    for part in ("rerouting", "net_lost_trade", "total"):
        out[f"{part}_pct_gdp"] = 100 * out[f"{part}_usd"] / out["gdp_usd"]
    out["country"] = out["iso3"].map(gdp["country"]).fillna("Central Asia (5 countries)")
    out["provisional"] = out["iso3"].isin(config["incidence"]["provisional"])
    columns = ["scenario", "iso3", "country", "provisional", "rerouting_usd", "lost_trade_usd",
               "saved_shipping_usd", "net_lost_trade_usd", "total_usd", "gdp_usd", "rerouting_pct_gdp",
               "net_lost_trade_pct_gdp", "total_pct_gdp", "unserved_Mt", "unserved_value_usd"]
    return out[columns]


# ---------------------------------------------------------------------------
# Gateways: flows, shadow prices, binding gateway
# ---------------------------------------------------------------------------
def link_flows(network: model.Network, solution: model.Solution, config: dict) -> pd.DataFrame:
    """Tonnes per year on every gateway link, by inland node, direction and class (Mt)."""
    ca = config["central_asia"]
    nodes = set(ca["inland_nodes"].values())
    paths = network.paths
    on = (paths["link"] != "").to_numpy()
    rows = pd.DataFrame({"node": gateways.node_of(paths[on], nodes).to_numpy(),
                         "link": paths.loc[on, "link"].to_numpy(),
                         "direction": np.where(paths.loc[on, "o"].isin(nodes), "export", "import"),
                         "class": paths.loc[on, "class"].to_numpy(), "Mt": solution.x[on] / 1e6})
    table = rows.pivot_table(index=["node", "link", "direction"], columns="class", values="Mt",
                             aggfunc="sum", fill_value=0.0)
    table["total"] = table.sum(axis=1)
    table = table[table["total"] > 1e-6].reset_index()
    table["label"] = table["link"].map({link: spec["label"] for link, spec in ca["links"].items()})
    table["group"] = table["link"].map({link: spec["group"] or "" for link, spec in ca["links"].items()})
    return table


def gateway_rows(solution: model.Solution) -> pd.DataFrame:
    """Every gateway capacity row: capacity, flow, utilisation and shadow price."""
    capacity = solution.capacity[solution.capacity.index.str.startswith(gateways.PREFIX)]
    flow = solution.flows.reindex(capacity.index).fillna(0.0)
    return pd.DataFrame({"row": capacity.index, "capacity_Mt": capacity.to_numpy() / 1e6,
                         "flow_Mt": flow.to_numpy() / 1e6,
                         "utilisation": np.divide(flow, capacity, out=np.full(len(flow), np.nan),
                                                  where=capacity.to_numpy() > 0),
                         "shadow_price_usd_per_t": solution.shadow_price.reindex(capacity.index).to_numpy()})


def label_flows(solution: model.Solution, config: dict) -> pd.Series:
    """Tonnes per year through every gateway label of the gateways doc (G_CPC, G_MC_POTI, ...), Mt."""
    labels = sorted({spec["label"] for spec in config["central_asia"]["links"].values()})
    return solution.flows.reindex(labels).fillna(0.0) / 1e6


def binding_gateways(network: model.Network, solution: model.Solution, config: dict) -> pd.DataFrame:
    """
    For each inland node: which gateway capacity row holds its trade back most.
    The "loaded cost" of a route = its cost + the shadow prices of the capacity rows it crosses.
    Every route that is used has the lowest loaded cost of its pair (LP optimality); for
    unserved tonnes, the route with the lowest loaded cost is the one they would take if
    there were room. For each pair k of the node we take that route (the most used one on a tie)
    and, for each row on it with a positive shadow price,
        weight = tonnes of k x shadow price   (USD/yr: what the scarcity of that row costs k).
    Binding gateway = the gateway row (gw_...) with the largest summed weight; "none" if no
    gateway row binds. The largest non-gateway row (e.g. a closed strait) is reported too.
    """
    ca = config["central_asia"]
    prices = solution.shadow_price
    crossing = network.crosses.reindex(prices.index, fill_value=0.0).to_numpy()
    loaded = network.paths["cost"].to_numpy() + prices.to_numpy() @ crossing
    paths = network.paths[["k", "o", "d"]].assign(loaded=loaded, x=solution.x)
    paths["node"] = gateways.node_of(paths, set(ca["inland_nodes"].values()))
    paths = paths[paths["node"].isin(ca["inland_nodes"].values())]
    lowest = paths.groupby("k")["loaded"].transform("min")
    near = paths[paths["loaded"] <= lowest + 1e-6 * np.maximum(1.0, lowest.abs())]
    best = near.sort_values(["k", "x"], ascending=[True, False]).drop_duplicates("k")
    tonnes = network.pairs["tonnes"].to_numpy()[best["k"].to_numpy()]
    on = crossing[:, best.index.to_numpy()] * (prices.to_numpy()[:, None] > TINY)
    weight = pd.DataFrame((on * prices.to_numpy()[:, None] * tonnes[None, :]).T, columns=prices.index)
    held = pd.DataFrame((on * tonnes[None, :]).T, columns=prices.index)
    weight["node"] = held["node"] = best["node"].to_numpy()
    weight, held = weight.groupby("node").sum(), held.groupby("node").sum()
    demand = best.assign(t=tonnes).groupby("node")["t"].sum()
    rows = []
    for iso3, node in ca["inland_nodes"].items():
        row = {"iso3": iso3, "node": node, "demand_Mt": demand.get(node, 0.0) / 1e6}
        for kind, mask in (("gateway", prices.index.str.startswith(gateways.PREFIX)),
                           ("other", ~prices.index.str.startswith(gateways.PREFIX))):
            w = weight.loc[node, mask] if node in weight.index else pd.Series(dtype=float)
            top = w.idxmax() if len(w) and w.max() > 0 else None
            row[f"binding_{kind}"] = top or "none"
            row[f"{kind}_shadow_price_usd_per_t"] = prices[top] if top else 0.0
            row[f"{kind}_tonnes_held_Mt"] = held.loc[node, top] / 1e6 if top else 0.0
            row[f"{kind}_weight_bn"] = w.max() / 1e9 if top else 0.0
        rows.append(row)
    return pd.DataFrame(rows)


def iranian_gateway_check(network: model.Network, solution: model.Solution, config: dict) -> dict:
    """
    Gateways doc §2.5 item 4: with Hormuz closed, the Iranian gateway must carry nothing to or
    from regions outside the Gulf. Checks the routes (every such route crosses 'ormuz') and the flows.
    """
    ca = config["central_asia"]
    link = "ir_bnd"
    region = ca["links"][link]["region"]
    paths = network.paths
    nodes = set(ca["inland_nodes"].values())
    other = np.where(paths["o"].isin(nodes), paths["d"], paths["o"])
    on = (paths["link"] == link).to_numpy()
    outside = on & (other != region)
    crosses_hormuz = network.crosses.loc["ormuz"].to_numpy() > 0
    return {"ir_bnd_Mt": solution.x[on].sum() / 1e6,
            "ir_bnd_outside_gulf_Mt": solution.x[outside].sum() / 1e6,
            "routes_outside_gulf": int(outside.sum()),
            "routes_outside_gulf_not_crossing_hormuz": int((outside & ~crosses_hormuz).sum())}


# ---------------------------------------------------------------------------
# Validation (gateways doc §2.6)
# ---------------------------------------------------------------------------
def validation_table(network, base, calibration: dict, config: dict) -> pd.DataFrame:
    """
    Modeled baseline gateway flows vs the observed 2025 volumes (Mt/yr). Modeled = the scaled
    model (demand x s); modeled / s = the same flow in BACI tonnes (before the scale factor).
    """
    ca = config["central_asia"]
    seen = ca["observed_2025_mt"]
    flows = link_flows(network, base, config)
    kaz_exports = flows[(flows["node"] == "INL_KAZ") & (flows["direction"] == "export")]

    def on(table, links, column="total"):
        return table.loc[table["link"].isin(links), column].sum()

    def through(group):
        return base.flows.get(group, 0.0) / 1e6

    ru_rail = ["ru_black_rail", "ru_baltic_rail"]
    rows = [
        ("CPC, Kazakh oil", through("gw_cpc"), seen["cpc_kaz_oil"], "gw_cpc", True, ""),
        ("Atyrau-Samara, Kazakh oil", through("gw_atyrau_samara"), seen["atyrau_samara"], "gw_atyrau_samara", True, ""),
        ("BTC, Kazakh oil (Aktau -> Baku -> Ceyhan)", through("gw_btc"), seen["btc_kaz_oil"], "gw_btc", True, ""),
        ("Kazakh oil, all three pipelines", through("gw_cpc") + through("gw_atyrau_samara") + through("gw_btc"),
         seen["cpc_kaz_oil"] + seen["atyrau_samara"] + seen["btc_kaz_oil"], "", False, "sum of the rows above"),
        ("Middle Corridor (TITR), total", through("gw_titr"), seen["titr_total"], "gw_titr", True,
         "observed includes transit of other countries (e.g. China); model: Central Asia only"),
        ("Russian rail, Kazakh exports", on(kaz_exports, ru_rail), seen["ru_rail_kaz_exports"], "gw_ru_rail", True,
         "model: rail to Russian Black Sea and Baltic ports only (no rail exports to third countries' land borders)"),
        ("Russian ports, Kazakh coal", on(kaz_exports, ru_rail, "dry_bulk") if "dry_bulk" in kaz_exports else 0.0,
         seen["ru_ports_kaz_coal"], "", False, "model: all dry bulk; observed: coal only"),
        ("Lianyungang (China-Kazakhstan terminal)", through("gw_cn_lyg"), seen["lianyungang"], "gw_cn_lyg", True,
         "observed includes Chinese transit cargo"),
        ("Iran, Kazakhstan", on(flows[flows["node"] == "INL_KAZ"], ["ir_bnd"]), seen["iran_kaz"], "", False, ""),
        ("Iran, Uzbekistan", on(flows[flows["node"] == "INL_UZB"], ["ir_bnd"]), seen["iran_uzb"], "", False, ""),
        ("Iran, all (gateway row)", through("gw_ir"), seen["iran_kaz"] + seen["iran_uzb"], "gw_ir", True, ""),
    ]
    table = pd.DataFrame(rows, columns=["gateway", "modeled_Mt", "observed_2025_Mt", "row", "ranked", "note"])
    table["modeled_unscaled_Mt"] = table["modeled_Mt"] / calibration["s"]
    table["modeled_over_observed"] = table["modeled_Mt"] / table["observed_2025_Mt"]
    table["capacity_Mt"] = [base.capacity.get(r, np.nan) / 1e6 if r else np.nan for r in table["row"]]
    table["shadow_price_usd_per_t"] = [base.shadow_price.get(r, np.nan) if r else np.nan for r in table["row"]]
    ranked = table["ranked"]
    table.loc[ranked, "rank_observed"] = table.loc[ranked, "observed_2025_Mt"].rank(ascending=False)
    table.loc[ranked, "rank_modeled"] = table.loc[ranked, "modeled_Mt"].rank(ascending=False)
    return table[["gateway", "observed_2025_Mt", "modeled_Mt", "modeled_unscaled_Mt", "modeled_over_observed",
                  "capacity_Mt", "shadow_price_usd_per_t", "rank_observed", "rank_modeled", "row", "note"]]


# ---------------------------------------------------------------------------
# All results of one network
# ---------------------------------------------------------------------------
def results(network, capacity, countries, config) -> dict:
    """Solve every scenario and build the tables of the gateways doc §2.5."""
    solutions = run_scenarios(network, capacity, config)
    base = next(iter(solutions.values()))
    base_money = scenarios.money(network, base)
    world, incidence, rows, flows, labels, binding = [], [], [], [], {}, []
    for label, solution in solutions.items():
        row = scenarios.change_row(label, base_money, scenarios.money(network, solution))
        row.update(scenarios.parts(network, base, solution, config))
        row.update(iranian_gateway_check(network, solution, config))
        world.append(row)
        rows.append(gateway_rows(solution).assign(scenario=label))
        flows.append(link_flows(network, solution, config).assign(scenario=label))
        labels[label] = label_flows(solution, config)
        binding.append(binding_gateways(network, solution, config).assign(scenario=label))
    incidence = ca_incidence(network, base, solutions, countries, config)
    ca5 = incidence[incidence["iso3"] == "CA5"].set_index("scenario")
    world = pd.DataFrame(world)
    world["ca5_total_bn"] = world["scenario"].map(ca5["total_usd"]) / 1e9
    world["ca5_total_pct_gdp"] = world["scenario"].map(ca5["total_pct_gdp"])
    return {"solutions": solutions, "base": base, "world": world, "incidence": incidence,
            "s5_caps": s5_caps(network, capacity, config),
            "rows": pd.concat(rows, ignore_index=True), "flows": pd.concat(flows, ignore_index=True),
            "labels": pd.DataFrame(labels), "binding": pd.concat(binding, ignore_index=True)}


# ---------------------------------------------------------------------------
# Sensitivity (gateways doc §2.4, §3.1, §3.3, §4)
# ---------------------------------------------------------------------------
def container_rate(config: dict, date: str) -> float:
    """
    General-cargo rail rate from a container price (gateways doc §3.3), USD per tonne-km:
    middle of the USD/FEU range / tonnes per FEU / (great-circle Xi'an -> Baku x circuity).
    """
    ca = config["central_asia"]
    where = gateways.points(config)
    km = gateways.great_circle_km(where["Xian"], where["Baku"], ca["earth_radius_km"]) * ca["circuity"]
    low, high = ca["container_usd_per_feu"][date]
    return (low + high) / 2 / ca["tonnes_per_feu"] / km


def sensitivity_variants(config: dict) -> list:
    """(parameter, setting, changed config) for every sensitivity run."""
    ca = config["central_asia"]
    change = sensitivity.changed
    runs = [("headroom (observed-flow gateways and TITR)", f"x{h}",
             change(config, ["central_asia", "headroom_override"], h)) for h in ca["sensitivity"]["headroom"]]
    runs += [("circuity", f"{c}", change(config, ["central_asia", "circuity"], c))
             for c in ca["sensitivity"]["circuity"]]
    runs += [("Atyrau-Samara capacity", f"x{f}",
              change(config, ["central_asia", "atyrau_samara_bpd"], ca["atyrau_samara_bpd"] * f))
             for f in ca["sensitivity"]["atyrau_samara"]]
    runs.append(("pipeline tariff", f"{ca['pipeline_tariff_upper_kzt']:,} KZT/t per 1,000 km",
                 change(config, ["central_asia", "pipeline_tariff_kzt_per_t_per_1000km"],
                        ca["pipeline_tariff_upper_kzt"])))
    for date in ca["container_usd_per_feu"]:
        rate = container_rate(config, date)
        runs.append(("general-cargo rail rate from container prices", f"{date}: {rate:.4f} USD/t-km",
                     change(config, ["central_asia", "rail_usd_per_tkm", "general"], round(rate, 5))))
    runs.append(("port handling", "Ust-Luga only", change(config, ["central_asia", "handling_links"],
                                                          ["ru_baltic_rail"])))
    return runs


def summary_rows(parameter: str, setting: str, s: float, found: dict, config: dict) -> list:
    """One row per scenario: Central Asia's cost, each country's cost / GDP, and the gateway shadow prices."""
    incidence = found["incidence"]
    prices = found["rows"].pivot_table(index="scenario", columns="row", values="shadow_price_usd_per_t", sort=False)
    out = []
    for row in found["world"].itertuples():
        part = incidence[incidence["scenario"] == row.scenario].set_index("iso3")
        entry = {"parameter": parameter, "setting": setting, "s": s, "scenario": row.scenario,
                 "d_social_world_bn": row.d_social_bn, "unserved_world_Mt": row.unserved_Mt,
                 "ca5_total_bn": row.ca5_total_bn,
                 "ca5_total_pct_gdp": row.ca5_total_pct_gdp}
        entry.update({f"{iso3}_pct_gdp": part.loc[iso3, "total_pct_gdp"] for iso3 in config["central_asia"]["inland_nodes"]})
        entry.update({f"price_{g}": prices.loc[row.scenario, g] for g in prices.columns})
        out.append(entry)
    return out


def inland_unscaled(network: model.Network, s: float, config: dict) -> model.Network:
    """
    The same network, but the trade of the inland nodes (INL_KAZ, ...) is NOT multiplied by the
    scale factor (s = 1 for every pair with an inland end; all other pairs keep s).
    Why: s is fitted on Malacca + Suez + Panama, which Central Asian trade hardly uses
    (limitation; human decision at the Checkpoint 4c review: one sensitivity run with s = 1).
    """
    nodes = set(config["central_asia"]["inland_nodes"].values())
    pairs = network.pairs
    inland = pairs["o"].isin(nodes) | pairs["d"].isin(nodes)
    factor = np.where(inland, 1 / s, 1.0)
    pairs = pairs.assign(tonnes=pairs["tonnes"] * factor, value_usd=pairs["value_usd"] * factor)
    return replace(network, pairs=pairs)


def inland_validation(network: model.Network, capacity: pd.Series, calibration: dict, config: dict) -> pd.DataFrame:
    """The gateway validation table of the run with s = 1 for the inland nodes' trade (modeled = BACI tonnes)."""
    unscaled = inland_unscaled(network, calibration["s"], config)
    table = validation_table(unscaled, model.solve(unscaled, capacity), {**calibration, "s": 1.0}, config)
    return table.drop(columns="modeled_unscaled_Mt")


def run_sensitivity(config: dict, friction: float, countries: pd.DataFrame, central: dict, s: float,
                    network: model.Network, capacity: pd.Series) -> pd.DataFrame:
    """
    Every variant: s re-fitted (Panama friction kept at the central value), then all scenarios.
    Last: the central network with s = 1 for the inland nodes' trade.
    """
    rows = summary_rows("central", "", s, central, config)
    for parameter, setting, changed_config in sensitivity_variants(config):
        changed_network, changed_capacity, _, calibration = model.baseline(changed_config, friction=friction)
        print(f"  {parameter}: {setting} (s = {calibration['s']:.4f})", flush=True)
        found = results(changed_network, changed_capacity, countries, changed_config)
        rows += summary_rows(parameter, setting, calibration["s"], found, changed_config)
    print("  scale factor: s = 1 for the INL_ pairs", flush=True)
    found = results(inland_unscaled(network, s, config), capacity, countries, config)
    rows += summary_rows("scale factor for INL_ pairs", "s = 1 (other pairs keep s)", s, found, config)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def short(label: str) -> str:
    """S1, S2, ..., S5-full, S6.5-full: the id at the start of a scenario label."""
    return label.split(" ")[0]


def print_report(found: dict, validation: pd.DataFrame, calibration: dict, config: dict) -> None:
    show = scenarios.show
    print(f"Baseline: s = {calibration['s']:.4f}, Panama friction = {calibration['friction']:.2f} USD/t")
    show("Validation (gateways doc §2.6): baseline gateway flows vs observed 2025 (Mt/yr; modeled = scaled by s):",
         validation.drop(columns=["row"]), 2)
    world = found["world"].assign(id=lambda t: t["scenario"].map(short))
    show("Scenarios - world change against S1 (bn USD/yr) and Central Asia (5 countries):",
         world[["scenario", "d_total_bn", "d_social_bn", "rerouting_bn", "net_lost_trade_bn", "unserved_Mt",
                "ca5_total_bn", "ca5_total_pct_gdp"]], 2)
    check = world[["scenario", "ir_bnd_Mt", "ir_bnd_outside_gulf_Mt", "routes_outside_gulf",
                   "routes_outside_gulf_not_crossing_hormuz"]]
    show("Check (S4, S5, S5-full): Iranian gateway with Hormuz closed - tonnes to/from outside the Gulf must be 0:", check, 3)
    flows = found["labels"].rename(columns=short)
    show("Flows by gateway label (Mt/yr, both directions):", flows.rename_axis("label").reset_index(), 2)
    prices = found["rows"].pivot_table(index="row", columns="scenario", values="shadow_price_usd_per_t", sort=False)
    show("Gateway shadow prices (USD per tonne of yearly capacity; empty = row not in that scenario):",
         prices.rename(columns=short).rename_axis("row").reset_index(), 2)
    used = found["rows"].pivot_table(index="row", columns="scenario", values="utilisation", sort=False)
    show("Gateway utilisation (flow / capacity):", used.rename(columns=short).rename_axis("row").reset_index(), 2)
    btc = found["rows"][found["rows"]["row"] == "gw_btc"].set_index("scenario")
    s2 = next(label for label in btc.index if short(label) == "S2")
    s1 = next(label for label in btc.index if short(label) == "S1")
    print(f"\nBTC as insurance (Kazakhstan uses BTC although it costs more than CPC, to diversify): "
          f"BTC flow at S1 {btc.loc[s1, 'flow_Mt']:.2f} Mt (capacity {btc.loc[s1, 'capacity_Mt']:.2f}); "
          f"shadow price with the Bosporus closed (S2) = {btc.loc[s2, 'shadow_price_usd_per_t']:.2f} USD per "
          f"tonne of yearly capacity = the value of that insurance.")
    show("S5 caps (validation B, stage 2: relative method, +-20% rule; Mt/yr):", found["s5_caps"], 2)
    incidence = found["incidence"]
    for value, title in (("total_pct_gdp", "total cost, % of GDP"),
                         ("rerouting_pct_gdp", "rerouting cost, % of GDP"),
                         ("net_lost_trade_pct_gdp", "net lost trade, % of GDP"),
                         ("total_usd", "total cost, bn USD/yr")):
        table = incidence.pivot_table(index="iso3", columns="scenario", values=value, sort=False)
        if value.endswith("_usd"):
            table = table / 1e9
        show(f"Central Asia incidence - {title} (CA5 = KAZ+UZB+KGZ+TJK+TKM):",
             table.rename(columns=short).rename_axis("iso3").reset_index(), 3)
    binding = found["binding"].assign(id=lambda t: t["scenario"].map(short))
    view = binding.pivot_table(index="iso3", columns="id", values="binding_gateway", aggfunc="first", sort=False)
    show("Binding gateway per country (largest tonnes x shadow price on the cheapest routes):",
         view.rename_axis("iso3").reset_index(), 2)
    view = binding.pivot_table(index="iso3", columns="id", values="binding_other", aggfunc="first", sort=False)
    show("Largest binding non-gateway row per country (chokepoints, pipelines):", view.rename_axis("iso3").reset_index(), 2)


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    quick = "--quick" in sys.argv
    config = model.load_yaml("config.yaml")
    network, capacity, _, calibration = model.baseline(config)
    countries = model.read_processed(config, "demand_countries.csv", keep_default_na=False)
    print("=" * 70)
    print("PHASE 4c - Central Asia gateways (docs/central_asia_gateways.md)")
    print("=" * 70)
    found = results(network, capacity, countries, config)
    validation = validation_table(network, found["base"], calibration, config)
    print_report(found, validation, calibration, config)

    validation.to_csv(TABLES / "ca_gateway_validation.csv", index=False)
    found["world"].to_csv(TABLES / "ca_scenarios.csv", index=False)
    found["incidence"].to_csv(TABLES / "ca_incidence.csv", index=False)
    found["rows"].to_csv(TABLES / "ca_gateway_shadow_prices.csv", index=False)
    found["flows"].to_csv(TABLES / "ca_gateway_flows.csv", index=False)
    found["binding"].to_csv(TABLES / "ca_binding_gateway.csv", index=False)
    found["s5_caps"].to_csv(TABLES / "ca_s5_caps.csv", index=False)
    unscaled = inland_validation(network, capacity, calibration, config)
    scenarios.show("Validation with s = 1 for the inland nodes' trade (sensitivity run; Mt/yr):",
                   unscaled.drop(columns=["row", "note"]), 2)
    unscaled.to_csv(TABLES / "ca_gateway_validation_s1.csv", index=False)
    written = ["ca_gateway_validation.csv", "ca_scenarios.csv", "ca_incidence.csv", "ca_gateway_shadow_prices.csv",
               "ca_gateway_flows.csv", "ca_binding_gateway.csv", "ca_s5_caps.csv", "ca_gateway_validation_s1.csv"]
    if not quick:
        print("\nSensitivity runs (Panama friction kept at the central value, s re-fitted):", flush=True)
        table = run_sensitivity(config, calibration["friction"], countries, found, calibration["s"], network, capacity)
        table.to_csv(TABLES / "ca_sensitivity.csv", index=False)
        written.append("ca_sensitivity.csv")
        main_rows = table[table["scenario"].map(short).isin(["S1", "S2", "S5", "S5-full", "S6.5"])]
        scenarios.show("Sensitivity - Central Asia cost (% of GDP) and Middle Corridor / BTC shadow prices:",
                       main_rows[["parameter", "setting", "scenario", "ca5_total_pct_gdp", "KAZ_pct_gdp",
                                  "UZB_pct_gdp", "KGZ_pct_gdp", "price_gw_titr", "price_gw_btc"]]
                       .assign(scenario=lambda t: t["scenario"].map(short)), 2)
    print(f"\nWrote {', '.join(written)} to {TABLES}")


if __name__ == "__main__":
    main()
