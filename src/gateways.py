"""
Phase 4c: the land gateways of Central Asia and Armenia (SPEC.md Phase 4c,
docs/central_asia_gateways.md = "the gateways doc").

Before Phase 4c every Central Asian country reached the sea only through the
Black Sea region (BLACK). Now each one is an inland node (INL_KAZ, INL_UZB,
INL_KGZ, INL_TJK, INL_TKM, INL_ARM) and reaches the sea through gateways:

    inland node ==land leg==> gateway port (e.g. Poti) --existing sea route--> destination

    export route = land leg to the gateway + a candidate sea route from the gateway's port
                   REGION (routes.csv) to the destination region (empty if they are the same region)
    import route = the same in reverse (rail gateways only; the oil pipelines flow out of Kazakhstan)

The sea leg starts at the region's representative port (e.g. Constanta for BLACK),
not at the gateway port itself (e.g. Poti): a simplification of the gateways doc §2.2.

Land cost per tonne (gateways doc §2.4), by class g:
    rail:      rail_usd_per_tkm[g] x km + handling at the port
    pipeline:  tariff (KZT per tonne per 1,000 km) / (KZT per USD) x km / 1,000
    Caspian:   routes across the Caspian (Middle Corridor, BTC) pay their Caspian km at
               1 / 0.775 instead of 1 (ships load only 75-80%):  extra = rate x caspian km x (1/0.775 - 1)
    km = the official TITR (or CPC) distance where there is one, otherwise
         great-circle distance x circuity 1.25 (great circle = shortest path on the globe).
Time on land (holding cost, human decision at the Checkpoint 4c review): the cargo's capital is tied up
on the rail leg too, so model.route_costs counts
    holding = value per tonne x holding_rate_per_day x (sailing days + land days)
    land days (rail) = the TITR transit time where the TITR table gives one (config fixed_km `days`),
                       otherwise km / rail_km_per_day (261.2 km/day, the TITR table average)
    land days (pipeline) = 0 (as for the bypass pipelines)

Capacity: each gateway capacity group (e.g. gw_titr = Middle Corridor to Poti AND to Turkiye)
is one LP row, written like a chokepoint: the group's name is added to the route's passages.
The route also carries the gateway's label (e.g. G_MC_POTI) so flows can be reported per gateway.

Run from the project folder:   python src/gateways.py
    (writes data/processed/gateway_land_legs.csv and data/processed/gateway_routes.csv for inspection)
"""

import math
import sys
from pathlib import Path

import pandas as pd
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PREFIX = "gw_"              # capacity rows of the gateways start with this
FIRST_ROUTE_ID = 200        # gateway route ids start here (sea 0, 1, ...; pipelines 100, ...)


def load_yaml(name: str) -> dict:
    """Read a YAML file from the project folder."""
    with open(PROJECT_ROOT / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------------------
# Places and distances
# ---------------------------------------------------------------------------
def great_circle_km(a: tuple, b: tuple, radius_km: float) -> float:
    """
    Shortest distance on the globe between a = (lat, lon) and b = (lat, lon), in km
    (haversine formula): h = sin^2(dlat/2) + cos(lat1) cos(lat2) sin^2(dlon/2),
    distance = 2 x radius x arcsin(sqrt(h)).
    """
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * radius_km * math.asin(math.sqrt(h))


def points(config: dict) -> dict:
    """Every named point as (lat, lon): origins, other places and the gateway ports (from PortWatch)."""
    ca = config["central_asia"]
    ports = pd.read_csv(PROJECT_ROOT / config["paths"]["processed_dir"] / "ports.csv").set_index("portid")
    found = {name: (p["lat"], p["lon"]) for name, p in {**ca["origins"], **ca["places"]}.items()}
    for name, portid in ca["ports"].items():
        found[name] = (float(ports.loc[portid, "lat"]), float(ports.loc[portid, "lon"]))
    return found


def origin_of(iso3: str, commodity_class: str, config: dict) -> str:
    """Kazakhstan: West (Atyrau) for liquid bulk, Centre (Karaganda) otherwise; other countries: the capital."""
    if iso3 != "KAZ":
        return iso3
    return "KAZ_west" if commodity_class in config["central_asia"]["kaz_west_classes"] else "KAZ_centre"


def land_km(origin: str, link: str, config: dict, where: dict) -> tuple:
    """
    Land distance (km) from an origin to a link's gateway port, where the number comes from,
    and the rail transit days (None when the TITR table gives no time for this leg).
    """
    ca = config["central_asia"]
    port = ca["links"][link]["port"]
    speed = ca["rail_km_per_day"]
    for fixed in ca["fixed_km"]:
        if fixed["origin"] == origin and fixed["link"] == link:
            days = fixed.get("days")
            if fixed.get("via"):
                extra = great_circle_km(where[fixed["via"]], where[port], ca["earth_radius_km"]) * ca["circuity"]
                days = days + extra / speed if days is not None else None
                return fixed["km"] + extra, f"fixed {fixed['km']} km to {fixed['via']} + great circle x circuity", days
            return float(fixed["km"]), "fixed (TITR or CPC length)", days
    return great_circle_km(where[origin], where[port], ca["earth_radius_km"]) * ca["circuity"], \
        "great circle x circuity", None


def land_days(mode: str, km: float, titr_days, config: dict) -> tuple:
    """Days the cargo spends on the land leg, and where the number comes from (pipelines: 0)."""
    if mode == "pipeline":
        return 0.0, "pipeline (no holding cost, ASSUMPTION)"
    if titr_days is not None:
        return float(titr_days), "TITR transit time"
    return km / config["central_asia"]["rail_km_per_day"], "km / average TITR rail speed (ASSUMPTION)"


def caspian_km(config: dict, where: dict) -> float:
    """Length of the Caspian crossing (great circle between the two Caspian ports of config)."""
    ca = config["central_asia"]
    return great_circle_km(where[ca["caspian"]["from"]], where[ca["caspian"]["to"]], ca["earth_radius_km"])


def pipeline_usd_per_tkm(config: dict) -> float:
    """Pipeline tariff in USD per tonne-km: KZT per tonne per 1,000 km / KZT per USD / 1,000."""
    ca = config["central_asia"]
    return ca["pipeline_tariff_kzt_per_t_per_1000km"] / config["currency"]["kzt_per_usd_2025"] / 1000


# ---------------------------------------------------------------------------
# Land legs and their cost
# ---------------------------------------------------------------------------
def land_legs(config: dict) -> pd.DataFrame:
    """
    One row per (inland node, link, class) that can be used: the land distance and the land
    cost per tonne (USD). Pipeline links are for liquid bulk only (crude oil, checked later).
    """
    ca = config["central_asia"]
    where = points(config)
    caspian = caspian_km(config, where)
    handled = ca["handling_links"]
    rows = []
    for iso3, node in ca["inland_nodes"].items():
        for link, spec in ca["links"].items():
            if iso3 not in spec["countries"]:
                continue
            for commodity_class in ca["rail_usd_per_tkm"]:
                if spec["mode"] == "pipeline" and commodity_class != "liquid_bulk":
                    continue
                origin = origin_of(iso3, commodity_class, config)
                km, km_source, titr_days = land_km(origin, link, config, where)
                days, days_source = land_days(spec["mode"], km, titr_days, config)
                if spec["mode"] == "rail":
                    rate = ca["rail_usd_per_tkm"][commodity_class]
                    handling = ca["handling_usd_per_t"] if handled == "all_rail" or link in handled else 0.0
                else:
                    rate, handling = pipeline_usd_per_tkm(config), 0.0
                extra = rate * caspian * (1 / ca["caspian"]["usable_load"] - 1) if spec.get("caspian") else 0.0
                rows.append({"node": node, "iso3": iso3, "link": link, "label": spec["label"],
                             "mode": spec["mode"], "class": commodity_class, "origin": origin,
                             "port": spec["port"], "region": spec["region"], "group": spec["group"] or "",
                             "km": km, "km_source": km_source, "days": days, "days_source": days_source,
                             "usd_per_tkm": rate,
                             "handling_usd_per_t": handling, "caspian_extra_usd_per_t": extra,
                             "land_usd_per_t": rate * km + handling + extra})
    return pd.DataFrame(rows)


def node_of(paths: pd.DataFrame, nodes: set) -> pd.Series:
    """The inland end of each path (its origin if that is an inland node, else its destination)."""
    return paths["o"].where(paths["o"].isin(nodes), paths["d"])


def land_cost(paths: pd.DataFrame, config: dict) -> pd.Series:
    """Land cost per tonne of every path (0 for sea and pipeline routes without a gateway)."""
    return land_value(paths, config, "land_usd_per_t")


def land_time(paths: pd.DataFrame, config: dict) -> pd.Series:
    """Days on land of every path (0 for sea and pipeline routes without a gateway)."""
    return land_value(paths, config, "days")


def land_value(paths: pd.DataFrame, config: dict, column: str) -> pd.Series:
    """One column of land_legs() for every path (0 for paths without a gateway)."""
    if not config.get("central_asia") or "link" not in paths:
        return pd.Series(0.0, index=paths.index)
    legs = land_legs(config).set_index(["node", "link", "class"])[column]
    nodes = set(config["central_asia"]["inland_nodes"].values())
    keys = pd.MultiIndex.from_arrays([node_of(paths, nodes), paths["link"], paths["class"]])
    cost = pd.Series(legs.reindex(keys).to_numpy(), index=paths.index)
    on_gateway = paths["link"] != ""
    if cost[on_gateway].isna().any():
        raise RuntimeError("A gateway path has no land leg (class not allowed on that link?)")
    return cost.fillna(0.0)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
def sea_legs_by_pair(routes: pd.DataFrame) -> dict:
    """(o, d) -> list of (length_nm, sail_days, passages) of the candidate sea routes."""
    legs = {}
    for r in routes.itertuples():
        passages = tuple(p for p in r.passages.split(";") if p)
        legs.setdefault((r.o, r.d), []).append((r.length_nm, r.sail_days, passages))
    return legs


def gateway_routes(sea: pd.DataFrame, config: dict) -> pd.DataFrame:
    """All gateway routes in the format of routes.csv, plus a column `link` (e.g. 'mc_poti')."""
    ca = config["central_asia"]
    legs = sea_legs_by_pair(sea)
    regions = sorted(set(sea["o"]) | set(sea["d"]))
    rows = []
    for iso3, node in ca["inland_nodes"].items():
        for link, spec in ca["links"].items():
            if iso3 not in spec["countries"]:
                continue
            port_region = spec["region"]
            tags = (spec["label"],) + ((spec["group"],) if spec["group"] else ())
            directions = ["export"] if spec["mode"] == "pipeline" else ["export", "import"]
            for direction in directions:
                for other in regions:
                    start, end = (port_region, other) if direction == "export" else (other, port_region)
                    options = [(0.0, 0.0, ())] if start == end else legs.get((start, end), [])
                    for length, days, passages in options:
                        o, d = (node, other) if direction == "export" else (other, node)
                        rows.append({"o": o, "d": d, "length_nm": length,
                                     "passages": ";".join(sorted(set(passages) | set(tags))),
                                     "sail_days": days, "pipeline": "", "link": link})
    table = pd.DataFrame(rows)
    table["route_id"] = FIRST_ROUTE_ID + table.groupby(["o", "d"]).cumcount()
    return table[["o", "d", "route_id", "length_nm", "passages", "sail_days", "pipeline", "link"]]


def with_gateway_routes(routes: pd.DataFrame, config: dict) -> pd.DataFrame:
    """The routes (link = '') followed by the gateway routes, if config has central_asia."""
    plain = routes.assign(link="")
    if not config.get("central_asia"):
        return plain
    sea = plain[plain["pipeline"] == ""]
    return pd.concat([plain, gateway_routes(sea, config)], ignore_index=True)


def keep_allowed(paths: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Drop gateway paths a pair may not use: the pipeline links carry crude oil only."""
    if not config.get("central_asia"):
        return paths
    mode = paths["link"].map({link: spec["mode"] for link, spec in config["central_asia"]["links"].items()})
    return paths[(mode != "pipeline") | paths["crude"].astype(bool)]


def add_class_rows(paths: pd.DataFrame, config: dict) -> pd.DataFrame:
    """
    Scenario 3 (Russian rail restricted for dry bulk): dry-bulk paths on the Russian rail links
    also carry the label of a dry-bulk-only row (gw_ru_rail_dry), so that row can be limited.
    """
    if not config.get("central_asia"):
        return paths
    rule = config["central_asia"]["restriction"]
    links = {link for link, spec in config["central_asia"]["links"].items() if spec["group"] == rule["group"]}
    marked = paths["link"].isin(links) & (paths["class"] == rule["class"])
    paths = paths.copy()
    paths.loc[marked, "passages"] = [ps + (rule["row"],) for ps in paths.loc[marked, "passages"]]
    return paths


# ---------------------------------------------------------------------------
# Capacities
# ---------------------------------------------------------------------------
def capacity(config: dict, policy: bool = False) -> pd.Series:
    """
    Tonnes per year of every gateway capacity group (gateways doc §3.1, §3.4):
      fixed numbers (CPC, BTC, Middle Corridor), Atyrau-Samara from barrels per day,
      and observed flow x headroom for Russian rail, Lianyungang and Iran.
    config central_asia.headroom_override (sensitivity) replaces every headroom and sets the
    Middle Corridor to its observed 2025 flow x that headroom. policy=True uses the policy targets.
    """
    ca = config["central_asia"]
    days, per_tonne = config["capacity"]["days_per_year"], config["pipelines"]["barrels_per_tonne"]
    mt = dict(ca["capacity_mt"])
    mt["gw_atyrau_samara"] = ca["atyrau_samara_bpd"] * days / per_tonne / 1e6
    override = ca.get("headroom_override")
    for group, rule in ca["observed_capacity"].items():
        mt[group] = rule["observed_mt"] * (override if override else rule["headroom"])
    if override:
        mt["gw_titr"] = ca["observed_2025_mt"]["titr_total"] * override
    if policy:
        mt.update(ca["policy_mt"])
    return pd.Series({group: value * 1e6 for group, value in mt.items()}, dtype=float)


def restricted(capacity_series: pd.Series, config: dict) -> pd.Series:
    """Scenario 3: add the dry-bulk row = (1 - cut) x the Russian rail capacity."""
    rule = config["central_asia"]["restriction"]
    extra = pd.Series({rule["row"]: (1 - rule["cut"]) * capacity_series[rule["group"]]})
    return pd.concat([capacity_series, extra])


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def ktz_check(config: dict) -> tuple:
    """KTZ 2025 freight revenue per tonne-km (KZT and USD), to compare with the TITR coal rate."""
    ca = config["central_asia"]
    kzt = ca["ktz_check"]["revenue_kzt_million"] * 1e6 / (ca["ktz_check"]["tkm_billion"] * 1e9)
    return kzt, kzt / config["currency"]["kzt_per_usd_2025"]


def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = load_yaml("config.yaml")
    processed = PROJECT_ROOT / config["paths"]["processed_dir"]
    legs = land_legs(config)
    legs.round({"km": 1, "days": 1, "usd_per_tkm": 5, "handling_usd_per_t": 2, "caspian_extra_usd_per_t": 2,
                "land_usd_per_t": 2}).to_csv(processed / "gateway_land_legs.csv", index=False)
    sea = pd.read_csv(processed / "routes.csv", keep_default_na=False).assign(pipeline="")
    routes = gateway_routes(sea, config)
    routes.to_csv(processed / "gateway_routes.csv", index=False)
    where = points(config)
    print("Land legs (USD per tonne; km = TITR/CPC where given, else great circle x circuity "
          f"{config['central_asia']['circuity']}):")
    view = legs.pivot_table(index=["node", "link"], columns="class", values="land_usd_per_t")
    km = legs.groupby(["node", "link"])[["km", "days"]].first().rename(columns=lambda c: c + " (first class)")
    print(pd.concat([km, view], axis=1).round(1).to_string())
    print(f"\nCaspian crossing Aktau -> Baku: {caspian_km(config, where):,.0f} km (great circle)")
    print(f"Pipeline tariff: {pipeline_usd_per_tkm(config) * 1000:.3f} USD per tonne per 1,000 km")
    kzt, usd = ktz_check(config)
    print(f"Rail cost check: KTZ 2025 revenue / tonne-km = {kzt:.2f} KZT = {usd:.4f} USD per t-km "
          f"(TITR coal rate {config['central_asia']['rail_usd_per_tkm']['dry_bulk']})")
    print("\nGateway capacities (Mt/yr):")
    print((capacity(config) / 1e6).round(2).to_string())
    print(f"\nGateway routes: {len(routes):,} over {len(routes[['o', 'd']].drop_duplicates())} region pairs")
    print(f"\nWrote {processed / 'gateway_land_legs.csv'} and {processed / 'gateway_routes.csv'}")


if __name__ == "__main__":
    main()
