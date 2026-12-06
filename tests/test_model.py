"""
Tests of the LP (SPEC.md §3.5), run on the real project data in data/processed/.

Tests 1-5 are SPEC §3.5; the others check SPEC §3.3 (tolls), §3.6 (ship size), §3.7 (friction)
§3.8 (bypass pipelines), Phase 4c (Central Asian gateways), Phase 4d (Model S) and the Checkpoint 5
answers (Kazakh CPC crude is not banned).

Run from the project folder:   python -m pytest tests -v
"""

import numpy as np
import pandas as pd
import pytest

import model

RELATIVE_TOLERANCE = 1e-6
ASIA_AND_GULF = ["CN_N", "CN_E", "CN_S", "JP", "KR", "SEA", "ID", "OCE", "IN_W", "IN_E", "GULF"]


@pytest.fixture(scope="module")
def baseline():
    """The scaled baseline network and its capacities (built once for all tests)."""
    config = model.load_yaml("config.yaml")
    network, capacity, _, _ = model.baseline(config)
    return config, network, capacity


def same_cost(a: float, b: float) -> bool:
    """Equal up to the solver's precision."""
    return abs(a - b) <= RELATIVE_TOLERANCE * max(abs(a), abs(b), 1.0)


def test_lp_always_feasible(baseline):
    """1. Thanks to the unserved variables u, there is always a solution, even with every chokepoint closed."""
    _, network, capacity = baseline
    for factor in (1.0, 0.5, 0.0):
        solution = model.solve(network, capacity * factor)  # raises if HiGHS finds no solution
        assert np.isfinite(solution.objective)


def test_closing_unused_chokepoint_changes_nothing(baseline):
    """
    2. Closing a chokepoint that no USED route crosses leaves the total cost unchanged.
    Real-data subset: only the trade among Asia, Oceania, India and the Gulf. It
    uses Malacca and Hormuz but never needs e.g. the Bosporus or Panama.
    """
    config, network, capacity = baseline
    routes = model.read_processed(config, "routes.csv", keep_default_na=False)
    pairs = network.pairs[network.pairs["o"].isin(ASIA_AND_GULF) & network.pairs["d"].isin(ASIA_AND_GULF)]
    columns = ["o", "d", "class", "energy", "crude", "tonnes", "value_usd", "value_per_tonne_usd"]
    subset = model.build_network(pairs[columns], routes, config)
    before = model.solve(subset, capacity)
    unused = [c for c in capacity.index if before.flows.get(c, 0.0) <= 1e-6]
    assert unused, "expected at least one chokepoint this trade does not use"
    assert len(unused) < len(capacity), "expected this trade to use at least one chokepoint"
    for chokepoint in unused:
        closed = capacity.copy()
        closed[chokepoint] = 0.0
        assert same_cost(model.solve(subset, closed).objective, before.objective), chokepoint


def test_cost_never_rises_when_capacity_grows(baseline):
    """3. More capacity at any one chokepoint never makes the plan more expensive."""
    _, network, capacity = baseline
    for chokepoint in capacity.index:
        costs = []
        for factor in (0.0, 0.25, 0.5, 0.75, 1.0, 1.5):
            changed = capacity.copy()
            changed[chokepoint] = capacity[chokepoint] * factor
            costs.append(model.solve(network, changed).objective)
        for smaller, larger in zip(costs, costs[1:]):
            assert larger <= smaller + RELATIVE_TOLERANCE * smaller, chokepoint


def test_shadow_prices_not_negative(baseline):
    """4. Every chokepoint shadow price is >= 0, at baseline and under stress (all capacities halved)."""
    _, network, capacity = baseline
    stressed = model.solve(network, capacity * 0.5)
    assert (stressed.shadow_price > 1e-9).any(), "the stress test should make some capacity bind"
    for solution in (model.solve(network, capacity), stressed):
        assert (solution.shadow_price >= -1e-9).all()


def test_every_pair_shipped_or_unserved(baseline):
    """5. For every pair k:  sum over routes of x[k,r] + u[k] = d[k]."""
    _, network, capacity = baseline
    solution = model.solve(network, capacity * 0.5)  # some trade unserved: a stronger test
    shipped = pd.Series(solution.x).groupby(network.paths["k"]).sum()
    total = shipped.reindex(network.pairs["k"], fill_value=0.0).to_numpy() + solution.u
    demand = network.pairs["tonnes"].to_numpy()
    assert np.allclose(total, demand, rtol=RELATIVE_TOLERANCE, atol=1e-3)
    assert solution.u.sum() > 0, "the stress test should leave some trade unserved"


def test_tolls_are_transfers(baseline):
    """
    Not in SPEC §3.5 (checks addition B): shipper cost = real resource cost + all toll revenue,
    and total cost = shipper cost + lost-trade penalty.
    """
    config, network, capacity = baseline
    solution = model.solve(network, capacity * 0.5)
    money = model.cost_breakdown(network, solution, config["costs"]["toll_recipient"])
    assert same_cost(money["shipper_cost"], money["real_cost"] + sum(money["toll_revenue"].values()))
    assert same_cost(money["total"], money["shipper_cost"] + money["lost_trade"])


def test_panama_ship_size_rule(baseline):
    """
    SPEC §3.6: for every pair k (one commodity class), the tonnes on routes through Panama are
    at most panama_eligible_share[class] x d[k]: only ships that fit the Neopanamax locks.
    Checked at baseline and with all capacities halved; flows by class must add up to all flows.
    """
    _, network, capacity = baseline
    through_panama = network.crosses.loc["panama"].to_numpy() == 1
    for solution in (model.solve(network, capacity), model.solve(network, capacity * 0.5)):
        on_panama = pd.Series(solution.x[through_panama]).groupby(
            network.paths["k"].to_numpy()[through_panama]).sum()
        pairs = network.pairs.set_index("k").loc[on_panama.index]
        limit = pairs["panama_share"] * pairs["tonnes"]
        assert (on_panama <= limit * (1 + RELATIVE_TOLERANCE) + 1e-3).all()
        assert np.allclose(solution.flows_by_class.sum(axis=1), solution.flows.reindex(
            solution.flows_by_class.index), rtol=RELATIVE_TOLERANCE)
    assert (solution.panama_size_price > 1e-9).any(), "expected some ship-size rows to bind"


def test_panama_friction_calibration(baseline):
    """
    SPEC §3.7: a higher Panama friction f never raises the Panama flow, and the calibrated f
    brings the baseline Panama flow close to the observed PortWatch flow (within 1%; the
    LP's flow moves in steps, so it cannot always hit the target exactly).
    """
    config, network, capacity = baseline
    observed = model.observed_annual(model.daily_tonnes_in_window(config), config)["panama"]
    flow = model.solve(network, capacity).flows["panama"]
    assert abs(flow - observed) <= 0.01 * observed
    flows = [model.solve(model.with_friction(network, f), capacity).flows["panama"]
             for f in (0.0, network.friction / 2, network.friction, 2 * network.friction, 4 * network.friction)]
    for lower_f, higher_f in zip(flows, flows[1:]):
        assert higher_f <= lower_f * (1 + RELATIVE_TOLERANCE)


def test_bypass_pipelines(baseline):
    """
    SPEC §3.8: only crude oil (HS 2709) uses pipeline routes, no pipeline route crosses the chokepoint
    its pipeline bypasses, and pipeline flows stay within capacity (also with Hormuz and Suez closed).
    """
    config, network, capacity = baseline
    on_pipeline = network.paths["pipeline"] != ""
    assert on_pipeline.any()
    assert network.paths.loc[on_pipeline, "crude"].all()
    assert set(network.paths.loc[on_pipeline, "class"]) == {"liquid_bulk"}  # HS 2709 is liquid bulk
    links = config["pipelines"]["links"]
    for name, passages in zip(network.paths.loc[on_pipeline, "pipeline"], network.paths.loc[on_pipeline, "passages"]):
        bypassed = {p for link in name.split("+") for p in links[link]["bypasses"]}
        assert not bypassed & set(passages), name
    closed = capacity.copy()
    closed[["ormuz", "suez"]] = 0.0
    for solution in (model.solve(network, capacity), model.solve(network, closed)):
        for group in model.pipeline_limits(capacity).index:
            assert solution.flows.get(group, 0.0) <= capacity[group] * (1 + RELATIVE_TOLERANCE) + 1e-3


def test_central_asia_gateways(baseline):
    """
    Phase 4c (docs/central_asia_gateways.md): gateway pipeline links carry crude oil out of
    Kazakhstan only; every gateway route carries its label and capacity row; gateway rows stay
    within capacity, also with the Russian rail restriction (dry bulk limited to 3%); with Hormuz
    closed the Iranian gateway carries nothing to or from regions outside the Gulf.
    """
    import central_asia
    import gateways

    config, network, capacity = baseline
    ca = config["central_asia"]
    paths = network.paths
    nodes = set(ca["inland_nodes"].values())
    mode = paths["link"].map({link: spec["mode"] for link, spec in ca["links"].items()})
    on_pipe = (mode == "pipeline").to_numpy()
    assert on_pipe.any()
    assert paths.loc[on_pipe, "crude"].all()
    assert paths.loc[on_pipe, "o"].isin(nodes).all()  # exports only
    for link, passages in zip(paths.loc[paths["link"] != "", "link"], paths.loc[paths["link"] != "", "passages"]):
        spec = ca["links"][link]
        assert spec["label"] in passages
        assert spec["group"] is None or spec["group"] in passages
    assert not (paths["o"].isin(nodes) & paths["d"].isin(nodes)).any()  # no inland-to-inland pairs
    rule = ca["restriction"]
    restricted = gateways.restricted(capacity, config)
    for solution in (model.solve(network, capacity), model.solve(network, restricted)):
        for row in solution.capacity.index[solution.capacity.index.str.startswith(gateways.PREFIX)]:
            assert solution.flows.get(row, 0.0) <= solution.capacity[row] * (1 + RELATIVE_TOLERANCE) + 1e-3, row
    assert restricted[rule["row"]] == pytest.approx((1 - rule["cut"]) * capacity[rule["group"]])
    closed = capacity.copy()
    closed["ormuz"] = 0.0
    check = central_asia.iranian_gateway_check(network, model.solve(network, closed), config)
    assert check["routes_outside_gulf_not_crossing_hormuz"] == 0
    assert check["ir_bnd_outside_gulf_Mt"] <= 1e-6


def test_penalty_floor_and_land_holding(baseline):
    """
    Checkpoint 4c review: (i) the lost-trade penalty is the revealed-preference floor
    P[k] = cheapest route cost of k + lost_trade_factor x value per tonne, so no pair outside the
    Central Asian gateways (which bind at baseline) is left unserved; (ii) rail legs of gateway routes
    count their days on land in the holding cost, pipelines do not.
    """
    config, network, capacity = baseline
    pairs, paths = network.pairs, network.paths
    cheapest = paths.groupby("k")["cost"].min().reindex(pairs["k"]).to_numpy()
    expected = cheapest + config["costs"]["lost_trade_factor"] * pairs["value_per_tonne_usd"].to_numpy()
    assert np.allclose(pairs["penalty"].to_numpy(), expected)
    solution = model.solve(network, capacity)
    nodes = set(config["central_asia"]["inland_nodes"].values())
    inland = (pairs["o"].isin(nodes) | pairs["d"].isin(nodes)).to_numpy()
    assert solution.u[~inland].sum() <= 1e-6 * pairs["tonnes"].sum()   # 0 up to the solver precision
    mode = paths["link"].map({link: spec["mode"] for link, spec in config["central_asia"]["links"].items()})
    assert (paths.loc[mode == "rail", "land_days"] > 0).all()
    assert (paths.loc[mode != "rail", "land_days"] == 0).all()
    holding = paths["value_per_tonne_usd"] * config["costs"]["holding_rate_per_day"] * (paths["sail_days"] + paths["land_days"])
    assert np.allclose(paths["holding"], holding)


def test_switching_model(baseline):
    """
    Phase 4d (Model S): the demand units of a region add up to its baseline crude imports; at the
    Model S baseline no supply unit ships more than S_i and no b-copy more than B_ij; the e-copies
    cost exactly delta more than the b-copies of the same route; a banned pair (Russian supply unit ->
    banning demand unit, Checkpoint 4d review) has no e-copy. delta in config.yaml agrees with the
    Pink Sheet file (data/processed/crude_spread_2024.csv).
    """
    import switching

    config, network, capacity = baseline
    delta = config["switching"]["delta_usd_per_t"]
    spread = model.read_processed(config, f"crude_spread_{config['switching']['spread_year']}.csv")
    assert round(spread["abs_spread"].mean() * config["pipelines"]["barrels_per_tonne"], 2) == pytest.approx(delta)
    crude = switching.crude_pairs(network)
    network_s = switching.model_s(network, config, delta)
    units = network_s.pairs[network_s.pairs["crude"].astype(bool)]
    by_region = units.groupby("d")["tonnes"].sum()
    assert np.allclose(by_region, crude.groupby("d")["tonnes"].sum().reindex(by_region.index))
    assert len(network_s.pairs) == len(network.pairs) - len(crude) + len(units)
    solution = model.solve(network_s, capacity)
    paths = network_s.paths.assign(x=solution.x)
    crude_paths = paths[paths["copy"] != ""]
    banned = crude_paths[crude_paths["exporter"].str.endswith(switching.RUSSIA)
                         & crude_paths["importer"].str.endswith(switching.BAN)]
    assert len(banned) > 0 and (banned["copy"] == "b").all()
    supply = switching.unit_pairs(crude, config).groupby("exporter")["tonnes"].sum()
    shipped = crude_paths.groupby("exporter")["x"].sum()
    assert (shipped <= supply.reindex(shipped.index) * (1 + 1e-6) + 1.0).all()
    b = crude_paths[crude_paths["copy"] == "b"].groupby(["exporter", "importer"]).agg(x=("x", "sum"), B=("B", "first"))
    assert (b["x"] <= b["B"] * (1 + 1e-6) + 1.0).all()
    key = ["exporter", "importer", "route_id"]
    both = crude_paths[crude_paths["copy"] == "b"].merge(crude_paths[crude_paths["copy"] == "e"], on=key,
                                                          suffixes=("_b", "_e"))
    assert len(both) > 0
    assert np.allclose(both["cost_e"] - both["cost_b"], delta)


def test_switching_calibration(baseline):
    """
    Checkpoint 4d review, step b: with the pair terms t fitted by inverse optimisation, the Model S
    baseline ships exactly the BACI bilateral crude pattern (no e-flow, no deviation).
    """
    import switching

    config, network, capacity = baseline
    base_f = model.solve(network, capacity)
    _, terms, network_s, _, base_s = switching.calibrated(network, base_f, capacity, config,
                                                         config["switching"]["delta_usd_per_t"])
    table = switching.bilateral(network_s, base_s)
    assert table["deviation_Mt"].abs().max() < 1e-3
    assert table["e_Mt"].sum() < 1e-3
    assert terms["t_usd_per_t"].notna().all()


def test_sanctions_spare_kazakh_cpc_crude(baseline):
    """
    Checkpoint 5 answers: the ban on Russian crude follows the country of ORIGIN. Kazakh crude shipped
    through the CPC pipeline and loaded at Novorossiysk is of Kazakh origin and not banned (OFAC FAQ 1020).
    In Model S its supply unit INL_KAZ keeps its routes through gw_cpc to the banning importers (b- and
    e-copies), while Russian crude loaded in the same region (BLACK:RUS) may not ship any new or extra
    tonnes to them (no e-copy; it keeps only its BACI 2024 trade, mostly Druzhba pipeline crude, SPEC §8).
    """
    import switching

    config, network, capacity = baseline
    network_s = switching.model_s(network, config, config["switching"]["delta_usd_per_t"])
    crude = network_s.paths[network_s.paths["copy"] != ""]

    kazakh = crude[crude["exporter"] == "INL_KAZ"]
    assert len(kazakh) > 0
    assert not kazakh["banned"].any()

    through_cpc = kazakh["passages"].apply(lambda passages: "gw_cpc" in passages)
    to_banning = kazakh["importer"].str.endswith(switching.BAN)
    cpc_to_banning = kazakh[through_cpc & to_banning]
    assert (cpc_to_banning["copy"] == "b").any()          # the 2024 trade (e.g. to MED_W:ban, EU_N:ban)
    assert (cpc_to_banning["copy"] == "e").any()          # and room to ship more
    assert cpc_to_banning["B"].max() > 1e6

    banned_exporters = crude.loc[crude["banned"], "exporter"].unique()
    assert len(banned_exporters) > 0
    assert all(exporter.endswith(switching.RUSSIA) for exporter in banned_exporters)
    russian_black_sea = crude[crude["exporter"] == "BLACK" + switching.RUSSIA]
    assert len(russian_black_sea) > 0
    russian_to_banning = russian_black_sea[russian_black_sea["importer"].str.endswith(switching.BAN)]
    assert russian_to_banning["banned"].all()
    assert (russian_to_banning["copy"] != "e").all()
