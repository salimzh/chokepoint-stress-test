"""
The chokepoint LP: build it, solve it, read its duals (SPEC.md §3.2-3.6).

The question the LP answers
---------------------------
Trade is split into commodity classes g (liquid bulk, dry bulk, general;
SPEC §3.6). Every region pair and class k = (o, d, g) must ship d[k] tonnes
per year (demand.csv). It can choose among the candidate routes r of (o, d)
(routes.csv). Shipping one tonne of k on route r costs c[k, r] dollars.
Chokepoint c can carry at most Cap[c] tonnes per year (all classes together).
Trade that cannot be shipped at all is "unserved" (u[k] tonnes) and costs a
penalty P[k] per tonne. The LP finds the cheapest plan:

    minimize    sum_k sum_r c[k,r] x[k,r]  +  sum_k P[k] u[k]
    subject to  sum_r x[k,r] + u[k] = d[k]                        for every k      (demand)
                sum of x[k,r] over routes r that cross c <= Cap[c]   for every capacitated c
                sum of x[k,r] over routes r through Panama
                                 <= panama_eligible_share[g] x d[k]  for every k  (ship size)
                x >= 0,  u >= 0

The ship-size rows say: only the part of a class carried on ships that fit
the Neopanamax locks can use Panama (the rest, e.g. crude on VLCCs or iron
ore on Capesizes, must take another route).

Route cost per tonne (SPEC §3.2, by class §3.6):
    c[k,r] = shipping_cost_per_tonne_nm[g] x length_nm[r]              shipping (fuel, crew, ship)
           + sum of tolls of the canals on route r                     tolls (Suez, Panama)
           + value_per_tonne[k] x holding_rate_per_day                  holding (cargo's capital
                                  x (sail_days[r] + land_days[r])      is tied up at sea and, on
                                                                       gateway routes, on the rail leg)
           + panama_friction f (only on routes through Panama, see below)
           + pipeline tariff x number of pipelines on route r (bypass pipelines, crude oil only,
                                                              see pipelines.py)
           + land cost of the land leg (Central Asian gateway routes only, Phase 4c,
                                       see gateways.py)
    P[k]   = c_min[k] + lost_trade_factor x value_per_tonne[k]
             c_min[k] = cost of the cheapest route of k at baseline (all routes open,
                        Panama friction included). A trade observed at baseline must be worth at
                        least what it costs to deliver; on top of that it loses a share of its value.
                        (Human decision at the Checkpoint 4c review: "revealed-preference floor".)

Tolls are transfers (human decision): they move money from shippers to Egypt
and Panama but use up nothing. So we report, for every solution,
    (i)   shipper cost        = sum c x            (tolls included),
    (ii)  real resource cost  = shipper cost - tolls  (Panama friction and pipeline tariffs stay in),
    (iii) toll revenue by canal = toll x tonnes through the canal.

Capacities and the scale factor (SPEC §3.4)
-------------------------------------------
    Cap[c] = 99th percentile of PortWatch daily tonnes at c (2019-01-01 to
             2023-10-31) x 365.
BACI tonnes (goods traded) and PortWatch tonnes (cargo on ships passing a
strait) measure different things, so all demand is multiplied by one factor s:
    s = observed tonnes through Malacca + Suez + Panama
        / modeled tonnes through Malacca + Suez + Panama (no capacity limits).
Without capacity limits the plan for demand s x d is exactly s times the plan
for d (the ship-size rows grow with d too), so after scaling the modeled sum
equals the observed sum exactly. The bypass pipelines keep their physical
capacity in this solve (it does not grow with s), so s is found by repeating
    s <- s x observed / modeled(s)
until it no longer changes (a few rounds).

Bypass pipelines (SPEC §3.8): each capacity group (e.g. Saudi East-West + UAE
Abu Dhabi) is one more "<=" row, written like a chokepoint row:
    sum of x[k,r] over routes r that use the group  <=  Cap[group].
Central Asian gateways (Phase 4c, gateways.py) work the same way: each gateway
capacity group (e.g. gw_titr, the Middle Corridor) is one more "<=" row. Pipeline
and gateway capacities are physical limits: they stay fixed while s is fitted.

Panama friction (in-sample calibration, SPEC §3.7)
--------------------------------------------------
Waiting, slot reservation and draft limits make Panama dearer than its toll.
One extra cost per tonne, f, is added to every route through Panama, and f
is chosen so that the baseline Panama flow equals the observed (PortWatch)
flow. This uses the baseline only; the 2024 and 2026 disruptions are NOT used
to choose any number (they stay out-of-sample validation). f counts as a real
resource cost (time and lost cargo space), not as toll revenue.

Run from the project folder:   python src/model.py      (Checkpoint 3 report)
"""

import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy import sparse
from scipy.optimize import linprog

import gateways
import pipelines

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLASSES = ["liquid_bulk", "dry_bulk", "general"]
ENERGY = {True: "energy", False: "non_energy"}  # reporting groups (HS 27, config energy_reporting)


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def load_yaml(name: str) -> dict:
    """Read a YAML file from the project folder."""
    with open(PROJECT_ROOT / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_processed(config: dict, name: str, **options) -> pd.DataFrame:
    """Read one CSV from data/processed/."""
    return pd.read_csv(PROJECT_ROOT / config["paths"]["processed_dir"] / name, **options)


def daily_tonnes_in_window(config: dict) -> pd.DataFrame:
    """PortWatch daily tonnes inside the pre-crisis window of config.yaml -> capacity."""
    cap = config["capacity"]
    return daily_tonnes(config, cap["window_start"], cap["window_end"])


def daily_tonnes(config: dict, start: str, end: str) -> pd.DataFrame:
    """
    PortWatch daily cargo tonnes of every searoute passage from `start` to `end`
    (both included). A passage mapped to several PortWatch chokepoints
    (sunda = Sunda + Lombok) gets their SUM. Columns: date, passage, tonnes.
    """
    cap = config["capacity"]
    daily = read_processed(config, "chokepoints_daily.csv", parse_dates=["date"])
    inside = daily[(daily["date"] >= start) & (daily["date"] <= end)]
    passage_of = {pid: passage for passage, ids in config["chokepoints"]["passage_to_portwatch"].items()
                  for pid in ids}
    inside = inside[inside["portid"].isin(passage_of)]
    table = pd.DataFrame({"date": inside["date"], "passage": inside["portid"].map(passage_of),
                          "tonnes": inside[cap["field"]]})
    return table.groupby(["date", "passage"], as_index=False)["tonnes"].sum()


def capacities(daily: pd.DataFrame, config: dict) -> pd.Series:
    """
    Cap[c] = percentile of daily tonnes x days_per_year, for the CAPACITATED
    chokepoints only (tonnes per year).
    """
    cap = config["capacity"]
    capacitated = daily[daily["passage"].isin(config["chokepoints"]["capacitated"])]
    percentile = capacitated.groupby("passage")["tonnes"].quantile(cap["percentile"] / 100)
    return percentile * cap["days_per_year"]


def observed_annual(daily: pd.DataFrame, config: dict) -> pd.Series:
    """Observed tonnes per year at every mapped passage: mean daily tonnes x days_per_year."""
    return daily.groupby("passage")["tonnes"].mean() * config["capacity"]["days_per_year"]


# ---------------------------------------------------------------------------
# The network: one row per (pair, class) k, one row per path (k, r)
# ---------------------------------------------------------------------------
@dataclass
class Network:
    """Everything the LP needs, apart from the capacities."""
    pairs: pd.DataFrame   # k: o, d, class, energy, crude, tonnes, value_usd, value_per_tonne_usd, panama_share,
                          #    cheapest_route_cost (c_min), penalty (P = c_min + lost_trade_factor x value)
    paths: pd.DataFrame   # variable x[k,r]: k, o, d, class, energy, crude, route_id, passages, pipeline, link,
                          #                  land_days, shipping, toll, holding, friction, pipeline_cost, land, cost
    crosses: pd.DataFrame  # 1 if path (column) crosses passage (row), else 0
    tolls: dict           # canal -> toll per tonne
    friction: float = 0.0  # Panama friction f, USD per tonne (calibrated, see calibrate())
    extra: tuple = None   # more "<=" rows over the paths (Phase 4d, switching.py): (sparse matrix,
                          # right-hand sides in tonnes, row names); None for the plain model


def total_cost(paths: pd.DataFrame) -> pd.Series:
    """
    c[k,r] = shipping + tolls + holding + Panama friction + pipeline tariffs + land leg (USD per tonne)
             + switching premium and calibrated pair term (Phase 4d paths only: columns `switching` and
               `calibration`, see switching.py).
    """
    cost = (paths["shipping"] + paths["toll"] + paths["holding"] + paths["friction"] + paths["pipeline_cost"]
            + paths["land"])
    for column in ("switching", "calibration"):
        if column in paths:
            cost = cost + paths[column]
    return cost


def real_cost(paths: pd.DataFrame) -> pd.Series:
    """The real resource part of c[k,r]: everything except the canal tolls (tolls are transfers)."""
    return paths["cost"] - paths["toll"]


def route_costs(paths: pd.DataFrame, config: dict, friction: float = 0.0) -> pd.DataFrame:
    """Add the six parts of c[k,r] (USD per tonne) and their sum; shipping rate by class; days on land."""
    costs = config["costs"]
    tolls = costs["toll_per_tonne"]
    tariff = config["pipelines"]["tariff_usd_per_t"] if config.get("pipelines") else 0.0
    rate = paths["class"].map(costs["shipping_cost_per_tonne_nm"])
    land_days = gateways.land_time(paths, config)        # 0 except on the rail legs of gateway routes
    paths = paths.assign(
        shipping=rate * paths["length_nm"],
        toll=[sum(tolls.get(p, 0.0) for p in ps) for ps in paths["passages"]],
        land_days=land_days,
        holding=paths["value_per_tonne_usd"] * costs["holding_rate_per_day"] * (paths["sail_days"] + land_days),
        friction=[friction if "panama" in ps else 0.0 for ps in paths["passages"]],
        pipeline_cost=[tariff * len(name.split("+")) if name else 0.0 for name in paths["pipeline"]],
        land=gateways.land_cost(paths, config))
    return paths.assign(cost=total_cost(paths))


def with_friction(network: Network, friction: float) -> Network:
    """
    The same network with Panama friction f (USD/t) on every route through Panama. The penalty
    floor c_min changes with f (for pairs whose cheapest route crosses Panama), so P is recomputed.
    """
    through = network.crosses.loc["panama"].to_numpy() if "panama" in network.crosses.index else 0.0
    paths = network.paths.assign(friction=friction * through)
    paths["cost"] = total_cost(paths)
    factor = network.pairs["penalty"] - network.pairs["cheapest_route_cost"]   # = lost_trade_factor x value
    pairs = with_penalty(network.pairs, paths, factor)
    return replace(network, pairs=pairs, paths=paths, friction=friction)


def with_penalty(pairs: pd.DataFrame, paths: pd.DataFrame, value_part: pd.Series) -> pd.DataFrame:
    """
    P[k] = c_min[k] + value_part[k], where c_min[k] = cost of the cheapest route of k
    and value_part = lost_trade_factor x value per tonne.
    """
    cheapest = paths.groupby("k")["cost"].min().reindex(pairs["k"]).to_numpy()
    return pairs.assign(cheapest_route_cost=cheapest, penalty=cheapest + value_part.to_numpy())


def scaled(network: Network, s: float) -> Network:
    """The same network with all demand (tonnes and value) multiplied by s (and the extra rows' limits too)."""
    extra = None
    if network.extra is not None:
        matrix, limit, names = network.extra
        extra = (matrix, limit * s, names)
    return replace(network, pairs=scale_demand(network.pairs, s), extra=extra)


def crossing_matrix(paths: pd.DataFrame) -> pd.DataFrame:
    """Rows = passages, columns = paths; entry 1 when the path crosses the passage."""
    names = sorted({p for ps in paths["passages"] for p in ps})
    return pd.DataFrame([[1.0 if name in ps else 0.0 for ps in paths["passages"]] for name in names],
                        index=names, columns=range(len(paths)))


def build_network(demand: pd.DataFrame, routes: pd.DataFrame, config: dict) -> Network:
    """
    Join demand and routes (sea routes and, if configured, pipeline routes and Central Asian
    gateway routes), compute costs, penalties and the crossing matrix. Pipeline routes (and the
    gateways' oil pipelines) are kept only for crude oil (demand column `crude`, HS 2709;
    config pipelines.crude_only).
    """
    costs = config["costs"]
    routes = gateways.with_gateway_routes(pipelines.with_pipeline_routes(routes, config), config)
    pairs = demand.reset_index(drop=True).copy()
    pairs["panama_share"] = pairs["class"].map(costs["panama_eligible_share"])
    if pairs["panama_share"].isna().any() or set(pairs["class"]) - set(costs["shipping_cost_per_tonne_nm"]):
        raise RuntimeError("A commodity class has no parameters in config.yaml -> costs")
    pairs["k"] = pairs.index
    paths = routes.merge(pairs[["o", "d", "k", "class", "energy", "crude", "value_per_tonne_usd"]], on=["o", "d"])
    if config.get("pipelines"):
        allowed = paths["crude"] if config["pipelines"]["crude_only"] else pd.Series(True, index=paths.index)
        paths = paths[(paths["pipeline"] == "") | allowed]
    paths = gateways.keep_allowed(paths, config)
    paths["passages"] = [tuple(s.split(";")) if s else () for s in paths["passages"]]
    paths = gateways.add_class_rows(paths, config)
    paths = route_costs(paths.sort_values(["k", "route_id"]).reset_index(drop=True), config)
    if set(pairs["k"]) - set(paths["k"]):
        raise RuntimeError("Some pairs with demand have no route")
    pairs = with_penalty(pairs, paths, costs["lost_trade_factor"] * pairs["value_per_tonne_usd"])
    return Network(pairs, paths, crossing_matrix(paths), dict(costs["toll_per_tonne"]))


def scale_demand(demand: pd.DataFrame, s: float) -> pd.DataFrame:
    """Multiply tonnes and value by s; value per tonne does not change."""
    return demand.assign(tonnes=demand["tonnes"] * s, value_usd=demand["value_usd"] * s)


# ---------------------------------------------------------------------------
# Solving
# ---------------------------------------------------------------------------
@dataclass
class Solution:
    """The optimal plan and what we read from it."""
    x: np.ndarray              # tonnes on each path (same order as network.paths)
    u: np.ndarray              # unserved tonnes of each k
    objective: float           # sum c x + sum P u   (USD per year)
    flows: pd.Series           # tonnes per year through every passage (all classes)
    flows_by_class: pd.DataFrame  # same, one column per class
    flows_by_energy: pd.DataFrame  # same, columns energy / non_energy (reporting groups)
    shadow_price: pd.Series    # USD per extra tonne of capacity, per capacitated chokepoint
    panama_size_price: pd.Series  # USD per extra eligible tonne, per k with a Panama route
    capacity: pd.Series        # the capacities used
    seconds: float             # solve time
    extra_price: pd.Series = None  # USD per extra tonne allowed, per extra row (Phase 4d), else None


def panama_size_rows(network: Network) -> tuple:
    """
    The ship-size rows: for every k with at least one route through Panama,
        sum of x[k,r] over those routes <= panama_share[k] x d[k].
    A k whose panama_share is empty (NaN) gets no row here: in Phase 4d the crude importers
    get their ship-size rows pair by pair instead (switching.py).
    Returns (sparse matrix over the paths, right-hand sides, the k of each row).
    """
    n_paths = len(network.paths)
    if "panama" not in network.crosses.index:
        return sparse.csr_matrix((0, n_paths)), np.array([]), np.array([], dtype=int)
    through = network.crosses.loc["panama"].to_numpy() > 0
    has_share = network.pairs["panama_share"].notna().to_numpy()[network.paths["k"].to_numpy()]
    panama_paths = np.flatnonzero(through & has_share)
    path_k = network.paths["k"].to_numpy()[panama_paths]
    row_ks = np.unique(path_k)
    row_of = {k: row for row, k in enumerate(row_ks)}
    matrix = sparse.csr_matrix((np.ones(len(panama_paths)), ([row_of[k] for k in path_k], panama_paths)),
                               shape=(len(row_ks), n_paths))
    limit = (network.pairs["panama_share"] * network.pairs["tonnes"]).to_numpy()[row_ks]
    return matrix, limit, row_ks


def lp_matrices(network: Network, capacity: pd.Series) -> dict:
    """
    The LP in the form scipy wants:  min c.z  s.t.  A_ub z <= b_ub,  A_eq z = b_eq,  z >= 0,
    with z = (x for every path, then u for every k). The "<=" rows are the
    capacity rows first, then the Panama ship-size rows, then the extra rows (Phase 4d only).
    """
    n_paths, n_pairs = len(network.paths), len(network.pairs)
    # Demand rows: k's row has a 1 for each of its paths and a 1 for u[k].
    path_part = sparse.csr_matrix((np.ones(n_paths), (network.paths["k"], np.arange(n_paths))),
                                  shape=(n_pairs, n_paths))
    a_eq = sparse.hstack([path_part, sparse.identity(n_pairs)], format="csr")
    # Capacity rows: chokepoint c's row has a 1 for each path crossing c (u is never in it).
    capacity_rows = sparse.csr_matrix(network.crosses.reindex(capacity.index, fill_value=0.0).to_numpy())
    size_rows, size_limit, size_ks = panama_size_rows(network)
    extra_rows, extra_limit = sparse.csr_matrix((0, n_paths)), np.array([])
    if network.extra is not None:
        extra_rows, extra_limit, _ = network.extra
    rows = sparse.vstack([capacity_rows, size_rows, extra_rows])
    a_ub = sparse.hstack([rows, sparse.csr_matrix((rows.shape[0], n_pairs))], format="csr")
    return {"c": np.concatenate([network.paths["cost"], network.pairs["penalty"]]),
            "A_eq": a_eq, "b_eq": network.pairs["tonnes"].to_numpy(),
            "A_ub": a_ub if rows.shape[0] else None,
            "b_ub": np.concatenate([capacity.to_numpy(), size_limit, extra_limit]) if rows.shape[0] else None,
            "size_ks": size_ks}


def group_flows(network: Network, x: np.ndarray, column: str, groups: dict) -> pd.DataFrame:
    """
    Tonnes through every passage, one column per group of paths:
    crossing matrix x (x of the paths whose `column` equals the group's value).
    `groups` maps a value of `column` to the name of the output column.
    """
    crosses = network.crosses.to_numpy()
    return pd.DataFrame({name: crosses @ np.where(network.paths[column] == value, x, 0.0)
                         for value, name in groups.items()}, index=network.crosses.index)


def solve(network: Network, capacity: pd.Series) -> Solution:
    """
    Solve the LP with HiGHS. `capacity` holds Cap[c] (tonnes/year) for the
    chokepoints that are limited; a chokepoint not listed has no limit.
    The Panama ship-size rows are always included.
    """
    lp = lp_matrices(network, capacity)
    start = time.perf_counter()
    result = linprog(lp["c"], A_ub=lp["A_ub"], b_ub=lp["b_ub"], A_eq=lp["A_eq"],
                     b_eq=lp["b_eq"], bounds=(0, None), method="highs")
    seconds = time.perf_counter() - start
    if result.status != 0:
        raise RuntimeError(f"LP not solved: {result.message}")
    n_paths, n_cap, n_size = len(network.paths), len(capacity), len(lp["size_ks"])
    x, u = result.x[:n_paths], result.x[n_paths:]
    # Sign convention of the duals (SPEC §3.3). scipy reports
    #     marginal[c] = d(objective) / d(b_ub[c]),
    # the change in total cost when Cap[c] grows by one tonne. More capacity
    # can only make the plan cheaper (or leave it unchanged), so marginal <= 0
    # for "<=" constraints in a minimisation. The shadow price is the SAVING
    # per extra tonne of capacity, a number >= 0:
    #     shadow price[c] = -marginal[c]   (USD per tonne of annual capacity)
    # It is 0 when the constraint is not binding (the chokepoint has spare room).
    # The same holds for the ship-size rows: saving per extra tonne allowed through Panama.
    marginals = result.ineqlin.marginals if lp["A_ub"] is not None else np.array([])
    by_class = group_flows(network, x, "class", {g: g for g in CLASSES})
    return Solution(x=x, u=u, objective=result.fun, flows=by_class.sum(axis=1), flows_by_class=by_class,
                    flows_by_energy=group_flows(network, x, "energy", ENERGY),
                    shadow_price=pd.Series(-marginals[:n_cap], index=capacity.index, dtype=float),
                    panama_size_price=pd.Series(-marginals[n_cap:n_cap + n_size], index=lp["size_ks"], dtype=float),
                    capacity=capacity, seconds=seconds,
                    extra_price=(pd.Series(-marginals[n_cap + n_size:], index=network.extra[2], dtype=float)
                                 if network.extra is not None else None))


# ---------------------------------------------------------------------------
# Reading a solution
# ---------------------------------------------------------------------------
def cost_breakdown(network: Network, solution: Solution, recipients: dict) -> dict:
    """
    The money in a solution (USD per year):
      shipper_cost   = sum c x                     (shipping + holding + tolls)
      toll_revenue   = toll[canal] x tonnes through the canal, per canal
      real_cost      = shipper_cost - all tolls    (tolls are transfers, not costs to the world;
                                                    Panama friction and pipeline tariffs stay in)
      friction       = Panama friction x tonnes through Panama (part of both costs above)
      lost_trade     = sum P u                     (penalty for unserved tonnes)
      total          = shipper_cost + lost_trade   (= the LP objective)
    """
    paths, x = network.paths, solution.x
    tolls = {f"{canal} ({recipients.get(canal, '?')})": toll * solution.flows.get(canal, 0.0)
             for canal, toll in network.tolls.items()}
    return {"shipper_cost": float(paths["cost"] @ x),
            "real_cost": float(real_cost(paths) @ x),
            "toll_revenue": tolls,
            "friction": float(paths["friction"] @ x),
            "pipeline_cost": float(paths["pipeline_cost"] @ x),
            "lost_trade": float(network.pairs["penalty"] @ solution.u),
            "total": solution.objective}


def group_costs(paths: pd.DataFrame, pairs: pd.DataFrame) -> dict:
    """Demand, unserved tonnes and the money of one group of k (paths carry x, pairs carry u)."""
    return {"demand_Mt": pairs["tonnes"].sum() / 1e6, "unserved_Mt": pairs["u"].sum() / 1e6,
            "unserved_value_bn": (pairs["value_per_tonne_usd"] @ pairs["u"]) / 1e9,
            "shipper_cost_bn": (paths["cost"] @ paths["x"]) / 1e9,
            "real_cost_bn": (real_cost(paths) @ paths["x"]) / 1e9,
            "tolls_bn": (paths["toll"] @ paths["x"]) / 1e9,
            "lost_trade_bn": (pairs["penalty"] @ pairs["u"]) / 1e9}


def costs_by_class(network: Network, solution: Solution) -> pd.DataFrame:
    """
    One row per class, then the total, then energy and non-energy (the same tonnes split
    the other way: HS 27 or not). Columns: see group_costs (bn USD/yr, Mt/yr).
    """
    paths = network.paths.assign(x=solution.x)
    pairs = network.pairs.assign(u=solution.u)
    rows = {g: group_costs(paths[paths["class"] == g], pairs[pairs["class"] == g]) for g in CLASSES}
    rows["total"] = group_costs(paths, pairs)
    for value, name in ENERGY.items():
        rows[name] = group_costs(paths[paths["energy"] == value], pairs[pairs["energy"] == value])
    return pd.DataFrame(rows).T


def unserved(network: Network, solution: Solution) -> dict:
    """Unserved tonnes and their value (value = tonnes x value per tonne), all and energy only."""
    energy = network.pairs["energy"].to_numpy()
    return {"tonnes": float(solution.u.sum()),
            "value_usd": float(network.pairs["value_per_tonne_usd"] @ solution.u),
            "energy_tonnes": float(solution.u[energy].sum()),
            "energy_value_usd": float(network.pairs["value_per_tonne_usd"].to_numpy()[energy] @ solution.u[energy])}


def pipeline_table(solution: Solution, config: dict) -> pd.DataFrame:
    """
    Each pipeline capacity group at baseline: capacity (EIA total, not spare), tonnes the model
    sends through it, spare capacity = capacity - use, utilisation and shadow price (Mt/yr, USD/t).
    """
    links = config["pipelines"]["links"]
    rows = []
    for group, cap in pipeline_limits(solution.capacity).items():
        used = solution.flows.get(group, 0.0)
        names = [name for name, link in links.items() if pipelines.PREFIX + link["group"] == group]
        rows.append({"group": group, "pipelines": ", ".join(names),
                     "capacity_Mt": cap / 1e6, "baseline_Mt": used / 1e6, "spare_Mt": (cap - used) / 1e6,
                     "utilisation": used / cap if cap > 0 else np.nan,
                     "shadow_price_usd_per_t": solution.shadow_price.get(group, 0.0)})
    return pd.DataFrame(rows)


def pipeline_limits(capacity: pd.Series) -> pd.Series:
    """The capacities of the bypass pipelines (physical limits that stay in every solve)."""
    return capacity[capacity.index.str.startswith(pipelines.PREFIX)]


def fixed_limits(capacity: pd.Series) -> pd.Series:
    """Pipeline and gateway capacities: physical limits, kept while the scale factor s is fitted."""
    return capacity[capacity.index.str.startswith((pipelines.PREFIX, gateways.PREFIX))]


def scale_factor(network: Network, observed: pd.Series, chokepoints: list, fixed: pd.Series = None,
                 rounds: int = 30) -> tuple:
    """
    s = observed / modeled tonnes through `chokepoints`, both summed, with no chokepoint
    capacity limits (ship-size rows and the `fixed` pipeline capacities kept).
    The pipelines do not grow with s, so s is found by repeating s <- s x observed / modeled(s).
    Returns (s, modeled sum at s divided by s, observed sum).
    """
    fixed = pd.Series(dtype=float) if fixed is None else fixed
    seen = observed.reindex(chokepoints).sum()
    s = 1.0
    for _ in range(rounds):
        free = solve(scaled(network, s), fixed)
        modeled = free.flows.reindex(chokepoints, fill_value=0.0).sum()
        new_s = s * seen / modeled
        if abs(new_s - s) <= 1e-7 * s:
            break
        s = new_s
    return s, modeled / s, seen


def calibrated_at(network: Network, friction: float, capacity: pd.Series, observed: pd.Series,
                  config: dict) -> dict:
    """
    For one value of the Panama friction f: the scale factor s(f) and the baseline
    Panama flow of the scaled network (with capacities). Returns a dict with both.
    """
    priced = with_friction(network, friction)
    s, modeled, seen = scale_factor(priced, observed, config["scale"]["chokepoints"], fixed_limits(capacity))
    flow = solve(scaled(priced, s), capacity).flows.get("panama", 0.0)
    return {"friction": friction, "s": s, "modeled": modeled, "observed": seen, "panama_flow": flow}


def calibrate(network: Network, capacity: pd.Series, observed: pd.Series, config: dict) -> dict:
    """
    In-sample calibration on the baseline (SPEC §3.4 and §3.7): find the Panama friction f
    so that the baseline Panama flow is the observed one (PortWatch pre-crisis mean).
    A higher f makes Panama dearer, so the Panama flow F(f) falls. Bisection: keep an
    interval [low, high] with F(low) > target >= F(high) and halve it until F is within
    the tolerance (the LP's flow moves in steps, so it may stop at the closest step).
    """
    rule = config["calibration"]["panama_friction"]
    target = observed["panama"]
    low, high = rule["search_usd_per_t"]
    best = calibrated_at(network, low, capacity, observed, config)
    if best["panama_flow"] <= target:  # no friction needed
        return {**best, "target": target}
    for _ in range(rule["max_steps"]):
        middle = calibrated_at(network, (low + high) / 2, capacity, observed, config)
        if abs(middle["panama_flow"] - target) < abs(best["panama_flow"] - target):
            best = middle
        if abs(middle["panama_flow"] - target) <= rule["tolerance_Mt"] * 1e6:
            break
        if middle["panama_flow"] > target:
            low = middle["friction"]
        else:
            high = middle["friction"]
    return {**best, "target": target}


def baseline(config: dict, demand: pd.DataFrame = None, routes: pd.DataFrame = None,
             friction: float = None) -> tuple:
    """
    Everything the scenarios start from: the SCALED network with the calibrated Panama
    friction, the capacities, the observed tonnes and the calibration (s, f and the sums
    they came from). `demand` and `routes` may be given (sensitivity runs); otherwise
    they are read from data/processed/. If `friction` is given, f is kept at that value
    and only s is recomputed (a sensitivity run that does not re-fit f).
    """
    if demand is None:
        demand = read_processed(config, "demand.csv")
    if routes is None:
        routes = read_processed(config, "routes.csv", keep_default_na=False)  # empty passages stay ""
    daily = daily_tonnes_in_window(config)
    observed = observed_annual(daily, config)
    capacity = capacities(daily, config)
    if config.get("pipelines"):
        capacity = pd.concat([capacity, pipelines.capacity(config)])
    if config.get("central_asia"):
        capacity = pd.concat([capacity, gateways.capacity(config)])
    unscaled = build_network(demand, routes, config)
    if friction is None:
        calibration = calibrate(unscaled, capacity, observed, config)
    else:
        calibration = {**calibrated_at(unscaled, friction, capacity, observed, config), "target": observed["panama"]}
    network = scaled(with_friction(unscaled, calibration["friction"]), calibration["s"])
    return network, capacity, observed, calibration


# ---------------------------------------------------------------------------
# Checkpoint 3 report
# ---------------------------------------------------------------------------
def fit_table(solution: Solution, observed: pd.Series, config: dict) -> pd.DataFrame:
    """Modeled vs observed tonnes per year at every mapped passage (million tonnes)."""
    chokepoints = config["chokepoints"]
    kind = {**{p: "capacitated" for p in chokepoints["capacitated"]},
            **{p: "validation only" for p in chokepoints["validation_only"]},
            **{p: "reporting only" for p in chokepoints["reporting_only"]}}
    ids = chokepoints["passage_to_portwatch"]
    names = read_processed(config, "chokepoints.csv").set_index("portid")["portname"]
    labels = chokepoints.get("labels") or {}
    table = pd.DataFrame({"passage": list(kind), "kind": list(kind.values())})
    table["portid"] = ["+".join(ids[p]) for p in table["passage"]]
    table["label"] = [labels.get(p, " + ".join(names[i] for i in ids[p])) for p in table["passage"]]
    table["observed_Mt"] = table["passage"].map(observed) / 1e6
    table["modeled_Mt"] = table["passage"].map(solution.flows).fillna(0.0) / 1e6
    table["modeled_over_observed"] = table["modeled_Mt"] / table["observed_Mt"]
    table["capacity_Mt"] = table["passage"].map(solution.capacity) / 1e6
    table["utilisation"] = table["modeled_Mt"] / table["capacity_Mt"]
    table["shadow_price_usd_per_t"] = table["passage"].map(solution.shadow_price)
    table = with_second_reference(table, config)
    groups = [group_row(name, members, table) for name, members in (config.get("passage_groups") or {}).items()]
    return pd.concat([table] + groups, ignore_index=True) if groups else table


def with_second_reference(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    """
    A second observed level for a few passages (config fit_second_reference, e.g. the Bosporus in 2024,
    the year of the BACI demand). Columns observed_<label>_Mt and modeled_over_observed_<label>,
    empty for the other passages. Reporting only.
    """
    second = config.get("fit_second_reference")
    if not second:
        return table
    level = observed_annual(daily_tonnes(config, second["start"], second["end"]), config)
    listed = table["passage"].isin(second["passages"])
    observed_col, ratio_col = f"observed_{second['label']}_Mt", f"modeled_over_observed_{second['label']}"
    table[observed_col] = table["passage"].map(level).where(listed) / 1e6
    table[ratio_col] = table["modeled_Mt"] / table[observed_col]
    return table


GROUP_LABELS = {"se_asian_straits": "Southeast Asian straits"}


def group_row(name: str, members: list, table: pd.DataFrame) -> pd.DataFrame:
    """One row for a group of passages (e.g. Southeast Asian straits): observed and modeled tonnes summed."""
    rows = table[table["passage"].isin(members)]
    observed, modeled = rows["observed_Mt"].sum(), rows["modeled_Mt"].sum()
    return pd.DataFrame([{"passage": name, "kind": "group", "portid": "+".join(rows["portid"]),
                          "label": GROUP_LABELS.get(name, name),
                          "observed_Mt": observed, "modeled_Mt": modeled, "modeled_over_observed": modeled / observed}])


def primary_rows(table: pd.DataFrame, config: dict) -> pd.DataFrame:
    """The fit rows used first: groups replace their members (Malacca and Sunda -> Southeast Asian straits)."""
    members = {p for group in (config.get("passage_groups") or {}).values() for p in group}
    return table[~table["passage"].isin(members)]


def individual_rows(table: pd.DataFrame) -> pd.DataFrame:
    """The fit rows of single passages (no groups)."""
    return table[table["kind"] != "group"]


def class_table(solution: Solution, passages: list) -> pd.DataFrame:
    """
    Modeled tonnes per passage (Mt/yr): by physical class, the total, then the same total
    split into energy (all HS 27) and non-energy, and the energy share.
    """
    flows = solution.flows_by_class.reindex(passages).fillna(0.0) / 1e6
    flows["total"] = flows.sum(axis=1)
    energy = solution.flows_by_energy.reindex(passages).fillna(0.0) / 1e6
    flows = flows.join(energy)
    flows["energy_share"] = flows["energy"] / flows["total"]
    return flows.rename_axis("passage").reset_index()


def correlations(table: pd.DataFrame) -> dict:
    """Pearson r of the levels and Spearman rank correlation (modeled vs observed)."""
    return {"pearson": table["modeled_Mt"].corr(table["observed_Mt"]),
            "spearman": table["modeled_Mt"].corr(table["observed_Mt"], method="spearman")}


def print_tolls(money: dict, config: dict) -> None:
    """Modeled toll revenue by canal (the three cost numbers, part iii)."""
    for canal, toll in config["costs"]["toll_per_tonne"].items():
        name = f"{canal} ({config['costs']['toll_recipient'][canal]})"
        print(f"  (iii) toll revenue {name:18s} {money['toll_revenue'][name] / 1e9:10,.2f} bn USD/yr   "
              f"(toll {toll} USD/t)")


def print_toll_check(money: dict, observed: pd.Series, config: dict) -> None:
    """
    Sanity check only (not a calibration target): modeled toll revenue against the
    official revenue, and the gap between PortWatch tonnes and the canal authority's tonnes.
    Because toll = official revenue / official cargo tonnes, the revenue ratio is exactly
    modeled tonnes / authority tonnes: this is a check of the canal tonnages.
    """
    costs = config["costs"]
    print("\nToll revenue - SANITY CHECK ONLY (not used to calibrate anything):")
    for canal in costs["toll_per_tonne"]:
        name = f"{canal} ({costs['toll_recipient'][canal]})"
        modeled, official = money["toll_revenue"][name], costs["official_toll_revenue_usd"][canal]
        authority, portwatch = costs["official_cargo_tonnes"][canal], observed[canal]
        print(f"  {canal:7s} model {modeled / 1e9:5.2f} bn vs official {official / 1e9:5.2f} bn "
              f"(ratio {modeled / official:.2f} = modeled / authority cargo tonnes).  Data gap: authority "
              f"{authority / 1e6:,.0f} Mt vs PortWatch {portwatch / 1e6:,.0f} Mt "
              f"(PortWatch / authority = {portwatch / authority:.2f}; different years and counting methods)")


def print_panama_size(network: Network, solution: Solution) -> None:
    """How often the ship-size limit binds, by class, and the largest limited pairs."""
    price = solution.panama_size_price
    binding = price[price > 1e-9]
    pairs = network.pairs.loc[binding.index]
    print(f"\nPanama ship-size rows: {len(price)}; binding: {len(binding)} "
          + str(pairs["class"].value_counts().to_dict()))
    top = pairs.assign(price=binding, limit_Mt=pairs["panama_share"] * pairs["tonnes"] / 1e6)
    for r in top.nlargest(6, "limit_Mt").itertuples():
        print(f"    {r.o}->{r.d} {r._3:11s} limit {r.limit_Mt:6.1f} Mt (share {r.panama_share}), "
              f"price {r.price:6.2f} USD/t")


def print_checkpoint(network: Network, solution: Solution, scale: dict, table: pd.DataFrame,
                     observed: pd.Series, config: dict) -> None:
    """Baseline report: calibration, costs, unserved, binding constraints, fit, classes, solve time."""
    money = cost_breakdown(network, solution, config["costs"]["toll_recipient"])
    lost = unserved(network, solution)
    print("=" * 70)
    print("BASELINE LP (commodity classes, calibrated Panama friction)")
    print("=" * 70)
    print(f"LP size: {len(network.paths):,} route variables x + {len(network.pairs)} unserved "
          f"variables u; {len(network.pairs)} demand rows, {len(solution.capacity)} capacity rows, "
          f"{len(solution.panama_size_price)} Panama ship-size rows")
    print("In-sample calibration on the baseline (the 2024 and 2026 disruptions are NOT used):")
    print(f"  Scale factor s = observed / modeled (Malacca + Suez + Panama, no capacity limits) = "
          f"{scale['observed'] / 1e6:,.0f} / {scale['modeled'] / 1e6:,.0f} Mt = {scale['s']:.4f}")
    print(f"  Panama friction f = {scale['friction']:.2f} USD/t -> baseline Panama flow "
          f"{scale['panama_flow'] / 1e6:,.1f} Mt vs observed {scale['target'] / 1e6:,.1f} Mt")
    print(f"Scaled demand: {network.pairs['tonnes'].sum() / 1e9:.2f} billion t, "
          f"{network.pairs['value_usd'].sum() / 1e12:.2f} trillion USD")
    print(f"\nBaseline total cost (LP objective):       {money['total'] / 1e9:10,.2f} bn USD/yr")
    print(f"  (i)   shipper cost incl. tolls:          {money['shipper_cost'] / 1e9:10,.2f} bn USD/yr")
    print(f"  (ii)  real resource cost excl. tolls:    {money['real_cost'] / 1e9:10,.2f} bn USD/yr"
          f"   (of which Panama friction {money['friction'] / 1e9:,.2f} bn)")
    print_tolls(money, config)
    print(f"  lost-trade penalty for unserved tonnes:  {money['lost_trade'] / 1e9:10,.2f} bn USD/yr")
    print(f"Unserved: {lost['tonnes'] / 1e6:,.2f} Mt, value {lost['value_usd'] / 1e9:,.2f} bn USD "
          f"(energy {lost['energy_tonnes'] / 1e6:,.2f} Mt)")
    print_toll_check(money, observed, config)
    print(f"\nBypass pipelines at baseline, crude oil only (capacity = EIA total, not spare; tariffs "
          f"{money['pipeline_cost'] / 1e9:,.2f} bn USD/yr):")
    print(pipeline_table(solution, config).round(2).to_string(index=False))
    print("  Crude exports the baseline already ships from the pipelines' exit regions (BACI Mt, before s): "
          + ", ".join(f"{r.exporter} from {r.from_region} {r.Mt:,.1f}"
                      for r in pipelines.already_in_baseline(config).itertuples()))
    binding = solution.shadow_price[solution.shadow_price > 1e-9]
    print(f"\nBinding capacity constraints: "
          + (", ".join(f"{p} ({v:,.2f} USD/t)" for p, v in binding.items()) if len(binding) else "none"))
    print_panama_size(network, solution)
    print("\nModeled vs observed (pre-crisis mean x 365), million tonnes per year:")
    print(table.drop(columns=["portid", "label"]).round(2).to_string(index=False))
    primary, single = primary_rows(table, config), individual_rows(table)
    r, r1 = correlations(primary), correlations(single)
    print(f"Correlation, primary ({len(primary)} rows, Southeast Asian straits combined): Pearson r = "
          f"{r['pearson']:.3f}, Spearman rho = {r['spearman']:.3f};  individual straits ({len(single)} rows): "
          f"Pearson r = {r1['pearson']:.3f}, Spearman rho = {r1['spearman']:.3f}")
    print("\nModeled flows by class, and energy (all HS 27) vs non-energy (Mt/yr):")
    print(class_table(solution, list(single["passage"])).round(2).to_string(index=False))
    print("\nCosts by class, total, and by energy / non-energy (bn USD/yr, Mt/yr):")
    print(costs_by_class(network, solution).round(2).to_string())
    print(f"\nSolve time (HiGHS): {solution.seconds * 1000:,.0f} ms")


def plot_fit(table: pd.DataFrame, path: Path) -> None:
    """
    Scatter of modeled vs observed tonnes with the line modeled = observed. `table` holds the
    primary rows (Southeast Asian straits as one point; the single straits are in the CSV).
    """
    import plotting as pl  # imported here so tests and the app do not need matplotlib

    fig, ax = pl.style(7.2, 7.2)
    top = 1.12 * max(table["observed_Mt"].max(), table["modeled_Mt"].max())
    ax.plot([0, top], [0, top], color=pl.AXIS, lw=1.2, zorder=1)
    diagonal = ax.text(top * 0.80, top * 0.82, "modeled = observed", color=pl.INK_2, fontsize=8,
            rotation=45, rotation_mode="anchor", ha="center")
    capped = table["kind"] == "capacitated"
    # Filled dots are drawn above the rings, so a dot that sits on a ring stays visible.
    ax.scatter(table.loc[capped, "observed_Mt"], table.loc[capped, "modeled_Mt"], s=64, color=pl.BLUE,
               edgecolor="white", linewidth=2, zorder=4, label="Capacitated in the LP")
    ax.scatter(table.loc[~capped, "observed_Mt"], table.loc[~capped, "modeled_Mt"], s=90,
               facecolor="white", edgecolor=pl.BLUE, linewidth=2, zorder=3,
               label="No capacity (validation / reporting only) or group")
    ax.set_xlim(0, top)
    ax.set_ylim(0, top)
    ax.set_aspect("equal")
    r = correlations(table)
    pl.finish(ax, f"Baseline fit: modeled vs observed cargo through chokepoints\n"
                  f"labels: modeled / observed Mt;  Pearson r = {r['pearson']:.2f}, "
                  f"Spearman rho = {r['spearman']:.2f}",
              "Observed, PortWatch 2019-01 to 2023-10 mean (Mt per year)", "Modeled baseline (Mt per year)")
    legend = ax.legend(loc="upper left", fontsize=8, frameon=False, labelcolor=pl.INK_2)
    fig.canvas.draw()
    pl.place_labels(ax, list(zip(table["observed_Mt"], table["modeled_Mt"])),
                    [f"{r.label}  {r.modeled_Mt:,.0f} / {r.observed_Mt:,.0f}" for r in table.itertuples()],
                    avoid=[legend.get_window_extent(fig.canvas.get_renderer()),
                           diagonal.get_window_extent(fig.canvas.get_renderer())])
    pl.save(fig, path)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = load_yaml("config.yaml")
    network, capacity, observed, scale = baseline(config)
    solution = solve(network, capacity)
    table = fit_table(solution, observed, config)
    tables = PROJECT_ROOT / "outputs" / "tables"
    table.to_csv(tables / "baseline_fit.csv", index=False)
    passages = list(individual_rows(table)["passage"]) + list(pipeline_limits(capacity).index)
    class_table(solution, passages).to_csv(tables / "baseline_flows_by_class.csv", index=False)
    costs_by_class(network, solution).to_csv(tables / "baseline_costs_by_class.csv", index_label="group")
    pipeline_table(solution, config).to_csv(tables / "baseline_pipelines.csv", index=False)
    pd.DataFrame([{"s": scale["s"], "modeled_Mt": scale["modeled"] / 1e6, "observed_Mt": scale["observed"] / 1e6,
                   "panama_friction_usd_per_t": scale["friction"], "panama_flow_Mt": scale["panama_flow"] / 1e6,
                   "panama_target_Mt": scale["target"] / 1e6}]).to_csv(tables / "calibration.csv", index=False)
    print_checkpoint(network, solution, scale, table, observed, config)
    figure = PROJECT_ROOT / "outputs" / "figures" / "baseline_fit.png"
    plot_fit(primary_rows(table, config), figure)
    print(f"\nWrote outputs/tables/baseline_fit.csv, baseline_flows_by_class.csv, "
          f"baseline_costs_by_class.csv, baseline_pipelines.csv, calibration.csv and {figure}")


if __name__ == "__main__":
    main()
