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
           + value_per_tonne[k] x holding_rate_per_day x sail_days[r]  holding (cargo's capital
                                                                       is tied up while at sea)
    P[k]   = lost_trade_factor x value_per_tonne[k]

Tolls are transfers (human decision): they move money from shippers to Egypt
and Panama but use up nothing. So we report, for every solution,
    (i)   shipper cost        = sum c x            (tolls included),
    (ii)  real resource cost  = shipper cost - tolls,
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
equals the observed sum exactly.

Run from the project folder:   python src/model.py      (Checkpoint 3 report)
"""

import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy import sparse
from scipy.optimize import linprog

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLASSES = ["liquid_bulk", "dry_bulk", "general"]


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
    """
    PortWatch daily cargo tonnes of every searoute passage, inside the
    pre-crisis window of config.yaml -> capacity. A passage mapped to several
    PortWatch chokepoints (sunda = Sunda + Lombok) gets their SUM.
    Columns: date, passage, tonnes.
    """
    cap = config["capacity"]
    daily = read_processed(config, "chokepoints_daily.csv", parse_dates=["date"])
    inside = daily[(daily["date"] >= cap["window_start"]) & (daily["date"] <= cap["window_end"])]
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
    pairs: pd.DataFrame   # k: o, d, class, tonnes, value_usd, value_per_tonne_usd, penalty, panama_share
    paths: pd.DataFrame   # variable x[k,r]: k, o, d, class, route_id, passages, shipping, toll, holding, cost
    crosses: pd.DataFrame  # 1 if path (column) crosses passage (row), else 0
    tolls: dict           # canal -> toll per tonne


def route_costs(paths: pd.DataFrame, costs: dict) -> pd.DataFrame:
    """Add the three parts of c[k,r] (USD per tonne) and their sum; shipping rate by class."""
    tolls = costs["toll_per_tonne"]
    rate = paths["class"].map(costs["shipping_cost_per_tonne_nm"])
    paths = paths.assign(
        shipping=rate * paths["length_nm"],
        toll=[sum(tolls.get(p, 0.0) for p in ps) for ps in paths["passages"]],
        holding=paths["value_per_tonne_usd"] * costs["holding_rate_per_day"] * paths["sail_days"])
    return paths.assign(cost=paths["shipping"] + paths["toll"] + paths["holding"])


def crossing_matrix(paths: pd.DataFrame) -> pd.DataFrame:
    """Rows = passages, columns = paths; entry 1 when the path crosses the passage."""
    names = sorted({p for ps in paths["passages"] for p in ps})
    return pd.DataFrame([[1.0 if name in ps else 0.0 for ps in paths["passages"]] for name in names],
                        index=names, columns=range(len(paths)))


def build_network(demand: pd.DataFrame, routes: pd.DataFrame, config: dict) -> Network:
    """Join demand and routes, compute costs, penalties and the crossing matrix."""
    costs = config["costs"]
    pairs = demand.reset_index(drop=True).copy()
    pairs["penalty"] = costs["lost_trade_factor"] * pairs["value_per_tonne_usd"]
    pairs["panama_share"] = pairs["class"].map(costs["panama_eligible_share"])
    if pairs["panama_share"].isna().any() or set(pairs["class"]) - set(costs["shipping_cost_per_tonne_nm"]):
        raise RuntimeError("A commodity class has no parameters in config.yaml -> costs")
    pairs["k"] = pairs.index
    paths = routes.merge(pairs[["o", "d", "k", "class", "value_per_tonne_usd"]], on=["o", "d"])
    paths["passages"] = [tuple(s.split(";")) if s else () for s in paths["passages"]]
    paths = route_costs(paths.sort_values(["k", "route_id"]).reset_index(drop=True), costs)
    if set(pairs["k"]) - set(paths["k"]):
        raise RuntimeError("Some pairs with demand have no route")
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
    shadow_price: pd.Series    # USD per extra tonne of capacity, per capacitated chokepoint
    panama_size_price: pd.Series  # USD per extra eligible tonne, per k with a Panama route
    capacity: pd.Series        # the capacities used
    seconds: float             # solve time


def panama_size_rows(network: Network) -> tuple:
    """
    The ship-size rows: for every k with at least one route through Panama,
        sum of x[k,r] over those routes <= panama_share[k] x d[k].
    Returns (sparse matrix over the paths, right-hand sides, the k of each row).
    """
    n_paths = len(network.paths)
    if "panama" not in network.crosses.index:
        return sparse.csr_matrix((0, n_paths)), np.array([]), np.array([], dtype=int)
    panama_paths = np.flatnonzero(network.crosses.loc["panama"].to_numpy())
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
    capacity rows first, then the Panama ship-size rows.
    """
    n_paths, n_pairs = len(network.paths), len(network.pairs)
    # Demand rows: k's row has a 1 for each of its paths and a 1 for u[k].
    path_part = sparse.csr_matrix((np.ones(n_paths), (network.paths["k"], np.arange(n_paths))),
                                  shape=(n_pairs, n_paths))
    a_eq = sparse.hstack([path_part, sparse.identity(n_pairs)], format="csr")
    # Capacity rows: chokepoint c's row has a 1 for each path crossing c (u is never in it).
    capacity_rows = sparse.csr_matrix(network.crosses.reindex(capacity.index, fill_value=0.0).to_numpy())
    size_rows, size_limit, size_ks = panama_size_rows(network)
    rows = sparse.vstack([capacity_rows, size_rows])
    a_ub = sparse.hstack([rows, sparse.csr_matrix((rows.shape[0], n_pairs))], format="csr")
    return {"c": np.concatenate([network.paths["cost"], network.pairs["penalty"]]),
            "A_eq": a_eq, "b_eq": network.pairs["tonnes"].to_numpy(),
            "A_ub": a_ub if rows.shape[0] else None,
            "b_ub": np.concatenate([capacity.to_numpy(), size_limit]) if rows.shape[0] else None,
            "size_ks": size_ks}


def class_flows(network: Network, x: np.ndarray) -> pd.DataFrame:
    """Tonnes through every passage, one column per class: crossing matrix x (x of that class)."""
    crosses = network.crosses.to_numpy()
    return pd.DataFrame({g: crosses @ np.where(network.paths["class"] == g, x, 0.0) for g in CLASSES},
                        index=network.crosses.index)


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
    n_paths, n_cap = len(network.paths), len(capacity)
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
    by_class = class_flows(network, x)
    return Solution(x=x, u=u, objective=result.fun, flows=by_class.sum(axis=1), flows_by_class=by_class,
                    shadow_price=pd.Series(-marginals[:n_cap], index=capacity.index, dtype=float),
                    panama_size_price=pd.Series(-marginals[n_cap:], index=lp["size_ks"], dtype=float),
                    capacity=capacity, seconds=seconds)


# ---------------------------------------------------------------------------
# Reading a solution
# ---------------------------------------------------------------------------
def cost_breakdown(network: Network, solution: Solution, recipients: dict) -> dict:
    """
    The money in a solution (USD per year):
      shipper_cost   = sum c x                     (shipping + holding + tolls)
      toll_revenue   = toll[canal] x tonnes through the canal, per canal
      real_cost      = shipper_cost - all tolls    (tolls are transfers, not costs to the world)
      lost_trade     = sum P u                     (penalty for unserved tonnes)
      total          = shipper_cost + lost_trade   (= the LP objective)
    """
    paths, x = network.paths, solution.x
    tolls = {f"{canal} ({recipients.get(canal, '?')})": toll * solution.flows.get(canal, 0.0)
             for canal, toll in network.tolls.items()}
    return {"shipper_cost": float(paths["cost"] @ x),
            "real_cost": float((paths["shipping"] + paths["holding"]) @ x),
            "toll_revenue": tolls,
            "lost_trade": float(network.pairs["penalty"] @ solution.u),
            "total": solution.objective}


def costs_by_class(network: Network, solution: Solution) -> pd.DataFrame:
    """Per class: demand, unserved tonnes, shipper cost, real cost, tolls, lost-trade penalty (USD/yr)."""
    paths = network.paths.assign(x=solution.x)
    pairs = network.pairs.assign(u=solution.u)
    rows = {}
    for g in CLASSES:
        p, k = paths[paths["class"] == g], pairs[pairs["class"] == g]
        rows[g] = {"demand_Mt": k["tonnes"].sum() / 1e6, "unserved_Mt": k["u"].sum() / 1e6,
                   "shipper_cost_bn": (p["cost"] @ p["x"]) / 1e9,
                   "real_cost_bn": ((p["shipping"] + p["holding"]) @ p["x"]) / 1e9,
                   "tolls_bn": (p["toll"] @ p["x"]) / 1e9,
                   "lost_trade_bn": (k["penalty"] @ k["u"]) / 1e9}
    table = pd.DataFrame(rows).T
    table.loc["total"] = table.sum()
    return table


def unserved(network: Network, solution: Solution) -> dict:
    """Unserved tonnes and their value (value = tonnes x value per tonne)."""
    return {"tonnes": float(solution.u.sum()),
            "value_usd": float(network.pairs["value_per_tonne_usd"] @ solution.u)}


def scale_factor(network: Network, observed: pd.Series, chokepoints: list) -> tuple:
    """
    s = observed / modeled tonnes through `chokepoints`, both summed, with no
    capacity limits (ship-size rows kept). Returns (s, modeled sum, observed sum).
    """
    free = solve(network, pd.Series(dtype=float))
    modeled = free.flows.reindex(chokepoints, fill_value=0.0).sum()
    seen = observed.reindex(chokepoints).sum()
    return seen / modeled, modeled, seen


def baseline(config: dict) -> tuple:
    """
    Everything the scenarios start from: the SCALED network, the capacities,
    the observed tonnes and the scale factor (with the sums it came from).
    """
    demand = read_processed(config, "demand.csv")
    routes = read_processed(config, "routes.csv", keep_default_na=False)  # empty passages stay ""
    daily = daily_tonnes_in_window(config)
    observed = observed_annual(daily, config)
    s, modeled, seen = scale_factor(build_network(demand, routes, config), observed,
                                    config["scale"]["chokepoints"])
    network = build_network(scale_demand(demand, s), routes, config)
    return network, capacities(daily, config), observed, {"s": s, "modeled": modeled, "observed": seen}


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
    return table


def class_table(solution: Solution, table: pd.DataFrame) -> pd.DataFrame:
    """Modeled tonnes per passage and class (Mt/yr), and the energy (liquid bulk) share."""
    flows = solution.flows_by_class.reindex(table["passage"]).fillna(0.0) / 1e6
    flows["total"] = flows.sum(axis=1)
    flows["liquid_share"] = flows["liquid_bulk"] / flows["total"]
    return flows.reset_index().rename(columns={"index": "passage"})


def correlations(table: pd.DataFrame) -> dict:
    """Pearson r of the levels and Spearman rank correlation (modeled vs observed)."""
    return {"pearson": table["modeled_Mt"].corr(table["observed_Mt"]),
            "spearman": table["modeled_Mt"].corr(table["observed_Mt"], method="spearman")}


def print_tolls(money: dict, config: dict) -> None:
    """Modeled toll revenue next to the official figures in config.yaml."""
    official = config["costs"]["official_toll_revenue_usd"]
    for canal, toll in config["costs"]["toll_per_tonne"].items():
        name = f"{canal} ({config['costs']['toll_recipient'][canal]})"
        modeled = money["toll_revenue"][name]
        print(f"  (iii) toll revenue {name:18s} {modeled / 1e9:10,.2f} bn USD/yr   (toll {toll} USD/t; "
              f"official {official[canal] / 1e9:.2f} bn; model / official = {modeled / official[canal]:.2f})")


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
                     config: dict) -> None:
    """Checkpoint 3: scale factor, costs, unserved, binding constraints, fit, classes, solve time."""
    money = cost_breakdown(network, solution, config["costs"]["toll_recipient"])
    lost = unserved(network, solution)
    print("=" * 70)
    print("CHECKPOINT 3 - baseline LP (with commodity classes)")
    print("=" * 70)
    print(f"LP size: {len(network.paths):,} route variables x + {len(network.pairs)} unserved "
          f"variables u; {len(network.pairs)} demand rows, {len(solution.capacity)} capacity rows, "
          f"{len(solution.panama_size_price)} Panama ship-size rows")
    print(f"Scale factor s = observed / modeled (Malacca + Suez + Panama, no capacity limits) = "
          f"{scale['observed'] / 1e6:,.0f} / {scale['modeled'] / 1e6:,.0f} Mt = {scale['s']:.4f}")
    print(f"Scaled demand: {network.pairs['tonnes'].sum() / 1e9:.2f} billion t, "
          f"{network.pairs['value_usd'].sum() / 1e12:.2f} trillion USD")
    print(f"\nBaseline total cost (LP objective):       {money['total'] / 1e9:10,.2f} bn USD/yr")
    print(f"  (i)   shipper cost incl. tolls:          {money['shipper_cost'] / 1e9:10,.2f} bn USD/yr")
    print(f"  (ii)  real resource cost excl. tolls:    {money['real_cost'] / 1e9:10,.2f} bn USD/yr")
    print_tolls(money, config)
    print(f"  lost-trade penalty for unserved tonnes:  {money['lost_trade'] / 1e9:10,.2f} bn USD/yr")
    print(f"Unserved: {lost['tonnes'] / 1e6:,.2f} Mt, value {lost['value_usd'] / 1e9:,.2f} bn USD")
    binding = solution.shadow_price[solution.shadow_price > 1e-9]
    print(f"\nBinding capacity constraints: "
          + (", ".join(f"{p} ({v:,.2f} USD/t)" for p, v in binding.items()) if len(binding) else "none"))
    print_panama_size(network, solution)
    print("\nModeled vs observed (pre-crisis mean x 365), million tonnes per year:")
    print(table.drop(columns=["portid", "label"]).round(2).to_string(index=False))
    r = correlations(table)
    print(f"Correlation over {len(table)} chokepoints: Pearson r = {r['pearson']:.3f}, "
          f"Spearman rho = {r['spearman']:.3f}")
    print("\nModeled flows by class (Mt/yr):")
    print(class_table(solution, table).round(2).to_string(index=False))
    print("\nCosts by class (bn USD/yr, Mt/yr):")
    print(costs_by_class(network, solution).round(2).to_string())
    print(f"\nSolve time (HiGHS): {solution.seconds * 1000:,.0f} ms")


# Where to write a label, as (dx, dy) in points from its dot and the text alignment. Labels not
# listed go just right of the dot. The middle cluster (Bab el-Mandeb, Sunda + Lombok, Hormuz) is
# stacked in a column right of the dots, and Cape of Good Hope goes above its dot. Tuned by eye
# for the baseline figure: if the numbers move and labels collide, adjust these.
DEFAULT_OFFSET = (8, 0, "left")
LABEL_OFFSETS = {
    "suez": (-8, 0, "right"),
    "babalmandab": (45, -11, "left"),
    "sunda": (17, -6, "left"),
    "ormuz": (20, 7, "left"),
    "south_africa": (0, 30, "center"),
    "panama": (10, 14, "left"),
}


def needs_leader(dx: float, dy: float) -> bool:
    """A label moved away from its dot gets a thin line back to the dot."""
    return abs(dy) > 5 or abs(dx) > 12


def plot_fit(table: pd.DataFrame, path: Path) -> None:
    """Scatter of modeled vs observed tonnes with the line modeled = observed."""
    import matplotlib  # imported here so tests and the app do not need a plotting backend
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, ink_2, axis, blue = "#191919", "#666666", "#c2c2c2", "#257de0"
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(7.2, 7.2))
    top = 1.12 * max(table["observed_Mt"].max(), table["modeled_Mt"].max())
    ax.plot([0, top], [0, top], color=axis, lw=1.2, zorder=1)
    ax.text(top * 0.80, top * 0.82, "modeled = observed", color=ink_2, fontsize=8,
            rotation=45, rotation_mode="anchor", ha="center")
    capped = table["kind"] == "capacitated"
    # Filled dots are drawn above the rings, so a dot that sits on a ring stays visible.
    ax.scatter(table.loc[capped, "observed_Mt"], table.loc[capped, "modeled_Mt"], s=64, color=blue,
               edgecolor="white", linewidth=2, zorder=4, label="Capacitated in the LP")
    ax.scatter(table.loc[~capped, "observed_Mt"], table.loc[~capped, "modeled_Mt"], s=90,
               facecolor="white", edgecolor=blue, linewidth=2, zorder=3,
               label="No capacity (validation / reporting only)")
    for row in table.itertuples():
        dx, dy, align = LABEL_OFFSETS.get(row.passage, DEFAULT_OFFSET)
        leader = dict(arrowstyle="-", color=axis, lw=0.8, shrinkA=1, shrinkB=5)
        ax.annotate(f"{row.label}  {row.modeled_Mt:,.0f} / {row.observed_Mt:,.0f}",
                    (row.observed_Mt, row.modeled_Mt), xytext=(dx, dy),
                    textcoords="offset points", ha=align, va="center", fontsize=8, color=ink,
                    bbox=dict(boxstyle="square,pad=0.15", facecolor="white", edgecolor="none"),
                    arrowprops=leader if needs_leader(dx, dy) else None, zorder=5)
    ax.set_xlim(0, top)
    ax.set_ylim(0, top)
    ax.set_aspect("equal")
    ax.set_xlabel("Observed, PortWatch 2019-01 to 2023-10 mean (Mt per year)", color=ink_2)
    ax.set_ylabel("Modeled baseline (Mt per year)", color=ink_2)
    r = correlations(table)
    ax.set_title(f"Baseline fit: modeled vs observed cargo through chokepoints\n"
                 f"labels: modeled / observed Mt;  Pearson r = {r['pearson']:.2f}, "
                 f"Spearman rho = {r['spearman']:.2f}", loc="left", fontsize=10, color=ink)
    ax.grid(color="#eeeeee", lw=0.6)
    ax.tick_params(colors=ink_2, labelsize=8)
    for spine in ax.spines.values():
        spine.set_color(axis)
    ax.legend(loc="upper left", fontsize=8, frameon=False, labelcolor=ink_2)
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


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
    class_table(solution, table).to_csv(tables / "baseline_flows_by_class.csv", index=False)
    costs_by_class(network, solution).to_csv(tables / "baseline_costs_by_class.csv", index_label="class")
    print_checkpoint(network, solution, scale, table, config)
    figure = PROJECT_ROOT / "outputs" / "figures" / "baseline_fit.png"
    plot_fit(table, figure)
    print(f"\nWrote outputs/tables/baseline_fit.csv, baseline_flows_by_class.csv, "
          f"baseline_costs_by_class.csv and {figure}")


if __name__ == "__main__":
    main()
