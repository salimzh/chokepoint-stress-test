"""
Chokepoint Stress-Test: the interactive app (SPEC.md §7, Phase 5).

Run from the project folder:   streamlit run app/streamlit_app.py

What it does
------------
You choose how much of each chokepoint's capacity is open (0-100%), or a preset
(Baseline, Red Sea 2024, Hormuz 2026, Hormuz + Bab-el-Mandeb 2026). The app solves the
LP of the main model (Model F, src/model.py) twice, for the baseline and for your
scenario, and shows what changes:
  - the change in total cost, the unserved trade (tonnes and value) and the lost-trade
    share (the substitutability index of SPEC §4.3, with its class and borderline flag);
  - a map: regions, chokepoints coloured by how full they are, and the pairs whose
    trade is rerouted most;
  - the 15 countries hit hardest (cost as % of GDP, SPEC §4.6);
  - the shadow prices of the capacity rows (USD per extra tonne of yearly capacity).

The app only reads precomputed files: config.yaml, regions.yaml, data/processed/*.csv and the
calibration (s, f) in outputs/tables/calibration.csv. Nothing is downloaded. The scale factor s
and the Panama friction f stay at their calibrated values when you move the parameter sliders.

A link can choose the preset:  http://localhost:8501/?preset=Hormuz+2026
Theme and toolbar: .streamlit/config.toml.
"""

import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import gateways   # noqa: E402
import model      # noqa: E402
import pipelines  # noqa: E402
import scenarios  # noqa: E402

# Colours: the reference palette of the project's figures (sequential blue ramp, steps 100-700;
# categorical slot 2 for the rerouted flows; status "critical" only for a closed chokepoint,
# always with the word "closed" next to it).
RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
FLOW_COLOUR = "#f47230"
CLOSED_COLOUR = "#dc3c3d"
INK, INK_2 = "#191919", "#666666"

ROW_NAMES = {"pipeline_saudi_uae": "East-West + Abu Dhabi pipelines", "pipeline_goreh_jask": "Goreh-Jask pipeline",
             "pipeline_sumed": "SUMED pipeline", "gw_cpc": "CPC pipeline (Kazakh oil)",
             "gw_btc": "BTC (Kazakh oil)", "gw_atyrau_samara": "Atyrau-Samara pipeline (Kazakh oil)",
             "gw_titr": "Middle Corridor (TITR)", "gw_ru_rail": "Russian rail (Central Asian exports)",
             "gw_ru_rail_dry": "Russian rail, dry bulk", "gw_cn_lyg": "China, Lianyungang", "gw_ir": "Iran, Bandar Abbas"}
PRESETS = ["Baseline", "Red Sea 2024", "Hormuz 2026", "Hormuz + Bab-el-Mandeb 2026"]
FIRST_LOAD_MESSAGE = ("First load takes about a minute: the model builds the shipping network once. "
                      "After that each scenario takes about a second.")


# ---------------------------------------------------------------------------
# Loading (once per session of the server)
# ---------------------------------------------------------------------------
def rgb(hex_colour: str) -> list:
    """'#257de0' -> [37, 125, 224]."""
    return [int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]


def ramp_colour(share: float) -> list:
    """Utilisation 0..1 -> a step of the sequential blue ramp (light = empty, dark = full)."""
    step = int(np.clip(np.floor(share * len(RAMP)), 0, len(RAMP) - 1))
    return rgb(RAMP[step])


def places(config: dict, regions: dict) -> pd.DataFrame:
    """Map position of every region (its representative port) and Central Asian node (its origin point)."""
    rows = [{"node": name, "lat": r["lat"], "lon": r["lon"], "label": f"{name}: {r['port']}"}
            for name, r in regions["regions"].items()]
    ca = config["central_asia"]
    for iso3, node in ca["inland_nodes"].items():
        origin = ca["origins"].get(iso3) or ca["origins"][f"{iso3}_centre"]
        rows.append({"node": node, "lat": origin["lat"], "lon": origin["lon"], "label": f"{node}: {origin['place']}"})
    return pd.DataFrame(rows).set_index("node")


def chokepoint_points(config: dict) -> pd.DataFrame:
    """Map position of every capacitated chokepoint (mean of its PortWatch points)."""
    points = model.read_processed(config, "chokepoints.csv").set_index("portid")
    rows = []
    for c in config["chokepoints"]["capacitated"]:
        ids = config["chokepoints"]["passage_to_portwatch"][c]
        ids = ids if isinstance(ids, list) else [ids]
        rows.append({"chokepoint": c, "name": scenarios.label_of(config, c),
                     "lat": points.loc[ids, "lat"].mean(), "lon": points.loc[ids, "lon"].mean()})
    return pd.DataFrame(rows).set_index("chokepoint")


def preset_shares(config: dict, base: model.Solution, capacity: pd.Series) -> dict:
    """
    Open capacity (% of Cap) of every chokepoint in each preset: the caps of validations A and B
    (relative method, SPEC §4.1-4.2, with the +-20% rule), i.e. baseline flow x observed ratio.
    """
    spec = config["scenarios"]
    reference = scenarios.reference_levels(config)[spec["cap_reference"]]
    chokepoints = config["chokepoints"]["capacitated"]
    windows = [("Red Sea 2024", spec["validation_red_sea"]["window"], spec["validation_red_sea"]["capped_at_observed"])]
    windows += [(f"{s['name']} 2026", s["window"], s["capped_at_observed"]) for s in spec["validation_2026"]["stages"]]
    out = {"Baseline": {c: 100.0 for c in chokepoints}}
    for name, window, listed in windows:
        now = scenarios.observed_level(config, *window)
        capped, _ = scenarios.caps_for_window(config, now, reference, listed)
        shares = {c: 100.0 for c in chokepoints}
        for c in capped:
            cap = scenarios.capped_capacity("relative", c, base, now, reference)
            shares[c] = round(float(min(100.0, 100 * cap / capacity[c])), 2)   # slider step: 0.01%
        out[name] = shares
    return out


@st.cache_resource(show_spinner=False)   # main() shows FIRST_LOAD_MESSAGE while this runs
def load() -> dict:
    """The calibrated Model F network, its capacities and everything the app shows next to it."""
    config = model.load_yaml("config.yaml")
    calibration = pd.read_csv(ROOT / "outputs" / "tables" / "calibration.csv").iloc[0]
    demand = model.read_processed(config, "demand.csv")
    routes = model.read_processed(config, "routes.csv", keep_default_na=False)
    capacity = model.capacities(model.daily_tonnes_in_window(config), config)
    if config.get("pipelines"):
        capacity = pd.concat([capacity, pipelines.capacity(config)])
    if config.get("central_asia"):
        capacity = pd.concat([capacity, gateways.capacity(config)])
    unscaled = model.build_network(demand, routes, config)
    network = model.scaled(model.with_friction(unscaled, float(calibration["panama_friction_usd_per_t"])),
                           float(calibration["s"]))
    base = model.solve(network, capacity)
    countries = model.read_processed(config, "demand_countries.csv")
    gdp = model.read_processed(config, "gdp.csv", keep_default_na=False).set_index("iso3")
    return {"config": config, "network": network, "capacity": capacity, "calibration": calibration,
            "shares": {"exporter": scenarios.country_shares(network, countries, "iso3_o"),
                       "importer": scenarios.country_shares(network, countries, "iso3_d")},
            "gdp": gdp, "presets": preset_shares(config, base, capacity),
            "places": places(config, model.load_yaml("regions.yaml")), "chokepoints": chokepoint_points(config)}


@st.cache_resource(max_entries=8, show_spinner=False)
def network_for(shipping: float, factor: float) -> model.Network:
    """
    The network with the parameter sliders applied: shipping cost per tonne-mile x `shipping`, and
    the lost-trade penalty P = c_min + factor x value per tonne (SPEC §3.2; c_min moves with shipping).
    """
    data = load()
    network = data["network"]
    if shipping == 1.0 and factor == data["config"]["costs"]["lost_trade_factor"]:
        return network
    paths = network.paths.assign(shipping=network.paths["shipping"] * shipping)
    paths["cost"] = model.total_cost(paths)
    pairs = model.with_penalty(network.pairs, paths, factor * network.pairs["value_per_tonne_usd"])
    return replace(network, paths=paths, pairs=pairs)


@st.cache_resource(max_entries=64, show_spinner=False)
def solved(shipping: float, factor: float, open_share: tuple) -> model.Solution:
    """Solve the LP with each capacitated chokepoint open at open_share[c] % of its capacity."""
    data = load()
    capacity = data["capacity"].copy()
    for c, share in zip(data["config"]["chokepoints"]["capacitated"], open_share):
        capacity[c] = capacity[c] * share / 100
    return model.solve(network_for(shipping, factor), capacity)


# ---------------------------------------------------------------------------
# What the app shows
# ---------------------------------------------------------------------------
def rerouted_pairs(network: model.Network, base: model.Solution, scenario: model.Solution) -> pd.DataFrame:
    """
    Tonnes of each region pair that change route (Mt/yr): half of sum over routes of |x_s - x_b|,
    minus half the change in unserved tonnes (trade that is lost is not rerouted).
    """
    moved = scenarios.per_pair(network, np.abs(scenario.x - base.x))
    lost = np.abs(scenario.u - base.u)
    table = network.pairs[["o", "d"]].assign(rerouted=np.maximum(moved - lost, 0.0) / 2 / 1e6,
                                             lost=(scenario.u - base.u) / 1e6)
    return table.groupby(["o", "d"], as_index=False)[["rerouted", "lost"]].sum()


def capacity_table(scenario: model.Solution, config: dict) -> pd.DataFrame:
    """Every capacity row: capacity, flow, utilisation and shadow price in the scenario."""
    cap = scenario.capacity
    rows = pd.DataFrame({"capacity_Mt": cap / 1e6, "flow_Mt": scenario.flows.reindex(cap.index).fillna(0.0) / 1e6,
                         "shadow_price": scenario.shadow_price})
    rows["utilisation"] = np.where(cap > 0, rows["flow_Mt"] / rows["capacity_Mt"].replace(0, np.nan), np.nan)
    rows["name"] = [ROW_NAMES.get(r, scenarios.label_of(config, r)) for r in rows.index]
    return rows


def map_layers(data: dict, table: pd.DataFrame, flows: pd.DataFrame) -> list:
    """Regions (grey dots), top rerouted pairs (arcs), chokepoints (coloured by utilisation)."""
    where = data["places"]
    regions = where.reset_index().assign(tooltip=lambda t: t["label"])
    points = data["chokepoints"].join(table[["capacity_Mt", "flow_Mt", "utilisation", "shadow_price"]])
    points["closed"] = points["capacity_Mt"] <= 1e-9
    points["colour"] = [rgb(CLOSED_COLOUR) if closed else ramp_colour(u)
                        for closed, u in zip(points["closed"], points["utilisation"].fillna(0.0))]
    points["tooltip"] = [f"{n}: closed" if closed else
                         f"{n}: {f:,.0f} of {c:,.0f} Mt/yr ({100 * u:.0f}% full), shadow price {p:,.2f} USD/t"
                         for n, closed, f, c, u, p in zip(points["name"], points["closed"], points["flow_Mt"],
                                                          points["capacity_Mt"], points["utilisation"].fillna(0.0),
                                                          points["shadow_price"])]
    points["text"] = [f"{n} (closed)" if closed else n for n, closed in zip(points["name"], points["closed"])]
    top = flows[flows["rerouted"] > 0.05].nlargest(15, "rerouted")
    top = top[top["o"].isin(where.index) & top["d"].isin(where.index)].copy()
    top[["from_lon", "from_lat"]] = where.loc[top["o"], ["lon", "lat"]].to_numpy()
    top[["to_lon", "to_lat"]] = where.loc[top["d"], ["lon", "lat"]].to_numpy()
    top["width"] = 2 + 10 * top["rerouted"] / max(top["rerouted"].max(), 1e-9) if len(top) else []
    top["tooltip"] = [f"{o} -> {d}: {r:,.1f} Mt/yr rerouted" for o, d, r in zip(top["o"], top["d"], top["rerouted"])]
    points = points.reset_index()
    return [
        pdk.Layer("ScatterplotLayer", regions, get_position=["lon", "lat"], get_radius=60000,
                  get_fill_color=rgb(INK_2) + [160], pickable=True),
        pdk.Layer("ArcLayer", top, get_source_position=["from_lon", "from_lat"],
                  get_target_position=["to_lon", "to_lat"], get_source_color=rgb(FLOW_COLOUR) + [150],
                  get_target_color=rgb(FLOW_COLOUR) + [150], get_width="width", pickable=True),
        pdk.Layer("ScatterplotLayer", points, get_position=["lon", "lat"], get_radius=160000,
                  get_fill_color="colour", get_line_color=rgb(INK), line_width_min_pixels=1, stroked=True,
                  pickable=True),
        pdk.Layer("TextLayer", points, get_position=["lon", "lat"], get_text="text", get_size=13,
                  get_color=rgb(INK), get_pixel_offset=[0, -18]),
    ]


def legend_html() -> str:
    """A small legend under the map: utilisation ramp, closed marker and rerouted arcs."""
    swatches = "".join(f'<span style="display:inline-block;width:18px;height:12px;background:{c}"></span>'
                       for c in RAMP)
    return (f'<div style="font-size:0.85rem;color:{INK_2}">Chokepoint utilisation: 0% {swatches} 100% &nbsp;|&nbsp; '
            f'<span style="display:inline-block;width:12px;height:12px;border-radius:6px;background:{CLOSED_COLOUR}">'
            f'</span> closed &nbsp;|&nbsp; '
            f'<span style="display:inline-block;width:18px;height:4px;background:{FLOW_COLOUR}"></span> '
            f'15 region pairs with the most rerouted tonnes (width = tonnes) &nbsp;|&nbsp; grey dots: regions</div>')


def apply_preset() -> None:
    """Move the capacity sliders to the chosen preset."""
    data = load()
    for c, share in data["presets"][st.session_state["preset"]].items():
        st.session_state[f"cap_{c}"] = share


def main() -> None:
    st.set_page_config(page_title="Chokepoint Stress-Test", layout="wide")
    # Shown at the top of the page while load() runs. st.spinner appears only after 0.5 s, so once
    # the network is cached (every later rerun and visit) the message does not show at all.
    with st.spinner(FIRST_LOAD_MESSAGE, show_time=True):
        data = load()
    config = data["config"]
    chokepoints = config["chokepoints"]["capacitated"]

    if "preset" not in st.session_state:
        # A link may choose the preset, e.g. http://localhost:8501/?preset=Hormuz+2026
        wanted = st.query_params.get("preset", "Baseline")
        st.session_state["preset"] = wanted if wanted in PRESETS else "Baseline"
        apply_preset()

    st.sidebar.header("Scenario")
    st.sidebar.selectbox("Preset", PRESETS, key="preset", on_change=apply_preset,
                         help="Caps of validations A and B (relative method, SPEC §4.1-4.2): baseline flow x the "
                              "observed change in the window, rounded to 0.01% of capacity.")
    for c in chokepoints:
        st.session_state.setdefault(f"cap_{c}", 100.0)
        st.sidebar.slider(f"{scenarios.label_of(config, c)}: open capacity (%)", 0.0, 100.0, step=0.01, key=f"cap_{c}")
    st.sidebar.header("Parameters")
    shipping = st.sidebar.slider("Shipping cost per tonne-mile (x central value)", 0.5, 1.5, 1.0, 0.05)
    factor = st.sidebar.slider("Lost-trade factor (penalty = cheapest route cost + factor x value)", 0.25, 1.0,
                               float(config["costs"]["lost_trade_factor"]), 0.05)
    st.sidebar.caption(f"Scale factor s = {data['calibration']['s']:.4f} and Panama friction "
                       f"f = {data['calibration']['panama_friction_usd_per_t']:.2f} USD/t stay at their calibrated values.")

    open_share = tuple(float(st.session_state[f"cap_{c}"]) for c in chokepoints)
    start = time.perf_counter()
    network = network_for(shipping, factor)
    base = solved(shipping, factor, tuple(100.0 for _ in chokepoints))
    scenario = solved(shipping, factor, open_share)
    base_money, scen_money = scenarios.money(network, base), scenarios.money(network, scenario)
    split = scenarios.parts(network, base, scenario, config)
    seconds = time.perf_counter() - start

    st.title("Chokepoint Stress-Test")
    st.caption("What it costs the world when maritime chokepoints lose capacity: a linear program of 2024 seaborne "
               "trade (main model: fixed bilateral demand). Change the sliders on the left.")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Change in total cost (USD/yr)", f"{(scenario.objective - base.objective) / 1e9:,.2f} bn",
              help="LP objective: shipping, tolls, holding cost, Panama friction, pipeline tariffs and lost trade.")
    k2.metric("Unserved trade (t/yr)", f"{scen_money['unserved_t'] / 1e6:,.1f} Mt",
              f"{(scen_money['unserved_t'] - base_money['unserved_t']) / 1e6:+,.1f} Mt vs baseline", delta_color="inverse")
    k3.metric("Value of unserved trade (USD/yr)", f"{scen_money['unserved_value'] / 1e9:,.1f} bn",
              f"{(scen_money['unserved_value'] - base_money['unserved_value']) / 1e9:+,.1f} bn vs baseline",
              delta_color="inverse")
    index = split["substitutability_index"]
    if np.isnan(index):
        k4.metric("Lost-trade share", "n/a", help="Shown when the scenario raises the social cost by at least 1 m USD.")
    else:
        flag = " (borderline)" if split["borderline"] else ""
        flag += " (clipped)" if split["index_clipped"] else ""
        k4.metric("Lost-trade share", f"{100 * index:.0f}%",
                  help="Net lost trade / change in social cost (SPEC §4.3). Above 50%: non-substitutable; "
                       "45-55%: borderline.")
        k4.caption(f"Class: **{split['classification']}**{flag}")
    central = shipping == 1.0 and factor == config["costs"]["lost_trade_factor"]
    why = " (Central Asian dry bulk; the gateways are full)" if central else ""
    st.caption(f"Change in social cost {split['rerouting_bn'] + split['net_lost_trade_bn']:,.2f} bn USD/yr = rerouting "
               f"{split['rerouting_bn']:,.2f} + net lost trade {split['net_lost_trade_bn']:,.2f}. Baseline: "
               f"{base_money['unserved_t'] / 1e6:,.1f} Mt unserved{why}. "
               f"Scenario LP solved in {scenario.seconds:.2f} s (HiGHS; the baseline solve is cached); "
               f"this page took {seconds:.2f} s to compute.")

    table = capacity_table(scenario, config)
    flows = rerouted_pairs(network, base, scenario)
    st.pydeck_chart(pdk.Deck(layers=map_layers(data, table, flows), map_style="light",
                             initial_view_state=pdk.ViewState(latitude=20, longitude=40, zoom=1.1),
                             tooltip={"text": "{tooltip}"}), height=520)
    st.markdown(legend_html(), unsafe_allow_html=True)

    left, right = st.columns([5, 6])
    hit = scenarios.incidence(network, base, scenario, data["shares"], config)
    hit = hit.join(data["gdp"][["country", "gdp_usd"]], how="left")
    hit["gdp_usd"] = pd.to_numeric(hit["gdp_usd"], errors="coerce")
    hit["cost_pct_gdp"] = 100 * hit["total_usd"] / hit["gdp_usd"]
    top = hit.nlargest(15, "cost_pct_gdp")
    left.subheader("15 most affected countries")
    left.dataframe(pd.DataFrame({"Country": top["country"], "Cost (bn USD/yr)": top["total_usd"] / 1e9,
                                 "Cost (% of GDP)": top["cost_pct_gdp"]}).rename_axis("ISO3"),
                   height=35 * (len(top) + 1) + 3,
                   column_config={"Cost (bn USD/yr)": st.column_config.NumberColumn(format="%.2f"),
                                  "Cost (% of GDP)": st.column_config.NumberColumn(format="%.2f")})
    left.caption("Each pair's cost change is shared 50/50 between exporters and importers, by BACI value; lost toll "
                 "revenue goes to Egypt (Suez) and Panama.")
    right.subheader("Shadow prices")
    shown = table[(table["shadow_price"] > 1e-6) | table.index.isin(chokepoints)].sort_values(
        "shadow_price", ascending=False)
    right.dataframe(pd.DataFrame({"Capacity row": shown["name"], "Shadow price (USD/t)": shown["shadow_price"],
                                  "Used (%)": 100 * shown["utilisation"], "Flow (Mt/yr)": shown["flow_Mt"]}),
                    hide_index=True, height=35 * (min(len(shown), 15) + 1) + 3,
                    column_config={"Capacity row": st.column_config.TextColumn(width="medium"),
                                   "Shadow price (USD/t)": st.column_config.NumberColumn(format="%.2f"),
                                   "Used (%)": st.column_config.NumberColumn(format="%.1f"),
                                   "Flow (Mt/yr)": st.column_config.NumberColumn(format="%.1f")})
    right.caption("Shadow price = what one more tonne of yearly capacity would save (USD). The seven chokepoints are "
                  "always listed; pipelines and Central Asian gateways only when they bind.")

    st.divider()
    st.caption(
        "Data: chokepoint transits from IMF PortWatch (portwatch.imf.org; UN Global Platform), data as of 2026-11-29; "
        "bilateral trade 2024 from CEPII BACI (Gaulier and Zignago 2010, HS22 V202601); sea routes from searoute "
        "(Python package 1.6.2); GDP from the World Bank WDI. Sources of every parameter: config.yaml and "
        "docs/parameters.md.  \n"
        "Limitations: regions instead of ports, fixed bilateral demand (no supplier switching, no price response), "
        "linear costs, no port congestion; disruptions are capacity caps. See README, Limitations.")


main()
