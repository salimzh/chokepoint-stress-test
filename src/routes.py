"""
Candidate sea routes between the region ports (SPEC.md §2.3).

The idea
--------
The LP model (Phase 3) decides how many tonnes travel on each route between
two regions. It can only choose among routes we give it, so for every ordered
pair of regions (o, d) we build a short "menu" of realistic alternatives.

A route is described by
    length_nm  its length in nautical miles (1 nm = 1.852 km),
    passages   the set of chokepoints ("passages") it crosses,
    sail_days  length_nm / (speed_knots x 24)   [1 knot = 1 nm per hour].

How we find alternatives (a "restriction search")
--------------------------------------------------
searoute finds the SHORTEST sea route on a network of shipping lanes. If we
forbid ("restrict") a passage, it returns the shortest route that avoids it.
  Step 1:  r0 = shortest route (the Northwest Passage is always forbidden).
  Step 2:  for each passage p on r0: shortest route that avoids p.
  Step 3:  for each route found in step 2: also avoid one more of ITS passages.
  Extra:   Asia <-> Europe pairs also get the route that avoids Suez, Sunda
           and Panama: through Malacca and around the Cape of Good Hope
           (config.yaml -> routing.cape_via_malacca).
  Step 4:  two routes with the same passage set count as one (keep the
           shorter); keep at most 8 routes per pair, shortest first.
Example: Shanghai -> Rotterdam.  r0 goes via Malacca + Bab-el-Mandeb + Suez
+ Gibraltar (10,514 nm). Avoiding Suez gives the Panama route (13,479 nm);
avoiding Suez AND Panama (depth 2) gives the Cape of Good Hope through Sunda
(13,834 nm); the extra candidate is the Cape through Malacca (14,010 nm).

Run from the project folder:
    python src/routes.py --checks-only   # only the sanity checks
    python src/routes.py                 # checks, all routes, report + map
    python src/routes.py --report-only   # report + map from the saved routes.csv
"""

import sys
import time
import warnings
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # draw to files, no window
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import searoute
import yaml
from matplotlib import patheffects
from matplotlib.collections import LineCollection

PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def load_yaml(name: str) -> dict:
    """Read a YAML file from the project folder."""
    with open(PROJECT_ROOT / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def region_points(regions: dict) -> dict:
    """
    Region code -> [lon, lat] of its port.

    Careful: searoute wants LONGITUDE FIRST, then latitude (x, y order).
    """
    return {code: [r["lon"], r["lat"]] for code, r in regions.items()}


# ---------------------------------------------------------------------------
# One searoute call
# ---------------------------------------------------------------------------
_route_cache = {}  # (origin, destination, restricted passages) -> route or None


def shortest_route(origin: list, destination: list, restricted: frozenset):
    """
    Shortest sea route that avoids every passage in `restricted`.

    Returns a dict {length_nm, passages, coords}, or None when no route
    exists (e.g. leaving the Persian Gulf with Hormuz forbidden).
    Results are remembered, because the restriction search asks the same
    question many times.
    """
    key = (tuple(origin), tuple(destination), restricted)
    if key not in _route_cache:
        _route_cache[key] = call_searoute(origin, destination, restricted)
    return _route_cache[key]


def call_searoute(origin: list, destination: list, restricted: frozenset):
    """
    Ask searoute once. 'No path' comes back as an empty line plus a warning.

    Points are passed as tuples: when both points snap to the same network
    node, searoute builds the line from our own points and needs them hashable.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # we detect 'no path' ourselves below
        feature = searoute.searoute(tuple(origin), tuple(destination), units="naut",
                                    restrictions=sorted(restricted),
                                    return_passages=True)
    coords = feature.geometry["coordinates"]
    if not coords:
        return None
    return {
        "length_nm": feature.properties["length"],
        # searoute returns passages in random order; sort so runs are identical
        "passages": tuple(sorted(feature.properties["traversed_passages"])),
        "coords": coords,
    }


# ---------------------------------------------------------------------------
# The restriction search for one pair (o, d)
# ---------------------------------------------------------------------------
def candidate_routes(origin: list, destination: list, always: frozenset,
                     max_routes: int, extra: tuple = ()) -> list:
    """
    SPEC.md §2.3 steps 1-4 for one ordered pair. Returns a list of routes,
    shortest first, each with a different passage set.

    `extra` holds additional restriction sets to try for this pair (e.g. the
    Cape-via-Malacca route for Asia-Europe pairs, see extra_restrictions).
    """
    found = []  # (route, restricted set that produced it)
    r0 = shortest_route(origin, destination, always)
    if r0 is None:
        return []
    found.append((r0, always))

    for restricted in extra:                        # extra candidates
        route = shortest_route(origin, destination, always | restricted)
        if route is not None:
            found.append((route, always | restricted))

    level1 = []
    for p in r0["passages"]:                        # step 2
        restricted = always | {p}
        route = shortest_route(origin, destination, restricted)
        if route is not None:
            level1.append((route, restricted))
    found.extend(level1)

    for route, restricted in level1:                # step 3 (depth 2)
        for q in route["passages"]:
            deeper = restricted | {q}
            route2 = shortest_route(origin, destination, deeper)
            if route2 is not None:
                found.append((route2, deeper))

    return keep_distinct_shortest(found, max_routes)  # step 4


def extra_restrictions(o: str, d: str, routing: dict) -> tuple:
    """
    Extra restriction sets for the pair (o, d), from config.yaml.

    Asia <-> Europe (both directions): forbid Suez, Sunda and Panama. The
    shortest remaining route goes through Malacca and around the Cape of Good
    Hope, the way ships went when they avoided the Red Sea in 2024.
    The depth-2 search alone finds only the Cape route through Sunda.
    """
    cape = routing["cape_via_malacca"]
    asia, europe = set(cape["asia"]), set(cape["europe"])
    if (o in asia and d in europe) or (o in europe and d in asia):
        return (frozenset(cape["restrict"]),)
    return ()


def keep_distinct_shortest(found: list, max_routes: int) -> list:
    """One route per passage set (the shortest), then the `max_routes` shortest."""
    best = {}
    for route, restricted in found:
        key = route["passages"]
        if key not in best or route["length_nm"] < best[key]["length_nm"]:
            best[key] = {**route, "restricted": restricted}
    ordered = sorted(best.values(), key=lambda r: r["length_nm"])
    return ordered[:max_routes]


# ---------------------------------------------------------------------------
# Sanity checks (SPEC.md §2.1)
# ---------------------------------------------------------------------------
def ports_snapped_inside_passages(points: dict) -> dict:
    """
    Region ports whose nearest network node lies INSIDE a passage (e.g. in
    the middle of the Panama Canal): every lane leaving that node belongs to
    a passage, so every route from the port would "cross" it. A node at the
    END of a passage (where it meets ordinary sea lanes) is fine.
    Returns {region: passage names} for the bad ports.
    """
    from searoute.searoute import get_graphs  # searoute's lane network
    network, _ = get_graphs(None, None, "networkx")
    bad = {}
    for code, (lon, lat) in points.items():
        node = network.kdtree.query((lon, lat))  # the node searoute snaps to
        tags = [data.get("passage") for _, _, data in network.edges(node, data=True)]
        if tags and all(tags):  # no ordinary (untagged) lane leaves this node
            bad[code] = sorted(set(tags))
    return bad


def run_sanity_checks(checks: list, points: dict, regions: dict, always: frozenset) -> bool:
    """
    Check that the SHORTEST route of some pairs crosses (or avoids) the right
    passages. This tests that every port sits on the correct side of its
    chokepoint (e.g. Jebel Ali inside Hormuz). Returns True if all pass.
    """
    print("=" * 70)
    print("ROUTE SANITY CHECKS (shortest route r0, Northwest Passage forbidden)")
    print("=" * 70)
    bad_ports = ports_snapped_inside_passages(points)
    print(f"[{'FAIL' if bad_ports else 'PASS'}] no region port snaps to a node inside a passage"
          + (f": {bad_ports}" if bad_ports else ""))
    all_ok = not bad_ports
    for check in checks:
        o, d = check["o"], check["d"]
        route = shortest_route(points[o], points[d], always)
        passages = set(route["passages"]) if route else set()
        missing = set(check.get("must_pass", [])) - passages
        wrong = set(check.get("must_avoid", [])) & passages
        ok = route is not None and not missing and not wrong
        all_ok = all_ok and ok
        length = f"{route['length_nm']:,.0f} nm" if route else "NO ROUTE"
        print(f"[{'PASS' if ok else 'FAIL'}] {o} ({regions[o]['port']}) -> "
              f"{d} ({regions[d]['port']}): {length}; passages: "
              f"{', '.join(sorted(passages)) or 'none'}")
        rule = []
        if check.get("must_pass"):
            rule.append(f"must pass {', '.join(check['must_pass'])}")
        if check.get("must_avoid"):
            rule.append(f"must avoid {', '.join(check['must_avoid'])}")
        print(f"       rule: {'; '.join(rule)}"
              + (f"  -> missing {sorted(missing)}" if missing else "")
              + (f"  -> crosses {sorted(wrong)}" if wrong else ""))
    return all_ok


# ---------------------------------------------------------------------------
# All pairs
# ---------------------------------------------------------------------------
def route_rows(o: str, d: str, routes: list, speed_knots: float) -> list:
    """Turn the routes of one pair into table rows (SPEC.md §2.3 step 5)."""
    return [{
        "o": o, "d": d, "route_id": route_id,
        "length_nm": round(route["length_nm"], 1),
        "passages": ";".join(route["passages"]),
        "sail_days": round(route["length_nm"] / (speed_knots * 24), 2),
    } for route_id, route in enumerate(routes)]


def build_all_routes(points: dict, always: frozenset, routing: dict) -> pd.DataFrame:
    """
    Run the restriction search for every ordered pair (o, d), o != d.

    Returns a table with SPEC's columns
    o, d, route_id, length_nm, passages, sail_days.
    route_id 0 is always the shortest route of the pair.
    """
    rows = []
    for o in points:
        for d in points:
            if o != d:
                routes = candidate_routes(points[o], points[d], always,
                                          routing["max_routes_per_pair"],
                                          extra_restrictions(o, d, routing))
                rows.extend(route_rows(o, d, routes, routing["speed_knots"]))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Checkpoint 2 report (text)
# ---------------------------------------------------------------------------
SAMPLE_PAIRS = [("GULF", "EU_N"), ("BLACK", "CN_S"), ("US_G", "CN_N"),
                ("SEA", "WAF"), ("SA_E", "IN_W")]


def print_checkpoint(table: pd.DataFrame, points: dict) -> None:
    """Pairs, routes-per-pair histogram, pairs without a route, samples."""
    expected = [(o, d) for o in points for d in points if o != d]
    counts = table.groupby(["o", "d"]).size()
    print("=" * 70)
    print("CHECKPOINT 2 - candidate routes")
    print("=" * 70)
    print(f"Ordered region pairs: {len(expected)} (28 x 27); with at least one route: {len(counts)}")
    no_route = [p for p in expected if p not in counts.index]
    print(f"Pairs with NO route: {no_route or 'none'}")
    print(f"Routes: {len(table):,}; mean {counts.mean():.2f} per pair; max {counts.max()}")
    print("\nRoutes per pair (histogram):")
    for n, pairs in counts.value_counts().sort_index().items():
        print(f"  {n} route{'s' if n > 1 else ' '}: {pairs:4d} pairs  {'#' * (pairs // 5)}")
    passages = Counter(p for s in table["passages"] if s for p in s.split(";"))
    print("\nRoutes crossing each passage:", dict(passages.most_common()))
    print_asymmetry(table)
    print("\nSample routes (shortest route r0 of 5 pairs):")
    for o, d in SAMPLE_PAIRS:
        r = table[(table["o"] == o) & (table["d"] == d)].iloc[0]
        print(f"  {o:6s} -> {d:6s} r0: {r.length_nm:8,.0f} nm, {r.sail_days:5.1f} days, "
              f"passages: {r.passages or 'none'}")
    print("\nFull menu for Shanghai (CN_E) -> Rotterdam (EU_N):")
    menu = table[(table["o"] == "CN_E") & (table["d"] == "EU_N")]
    print(menu.to_string(index=False))


def print_asymmetry(table: pd.DataFrame) -> None:
    """Compare o->d with d->o: same number of routes and same r0 length?"""
    r0 = table[table["route_id"] == 0].set_index(["o", "d"])["length_nm"]
    back = r0.copy()
    back.index = back.index.swaplevel()
    gap = (r0 - back.reindex(r0.index)).abs() / r0
    counts = table.groupby(["o", "d"]).size()
    flipped = counts.copy()
    flipped.index = flipped.index.swaplevel()
    differ = (counts != flipped.reindex(counts.index)).sum()
    print(f"Symmetry: largest r0 length difference o->d vs d->o: {100 * gap.max():.2f}%; "
          f"pairs whose route count differs from the reverse pair: {differ}")


# ---------------------------------------------------------------------------
# Checkpoint 2 map (outputs/figures/route_check.png)
# ---------------------------------------------------------------------------
# Colours: categorical slots 1-3 of the project palette (checked with the
# dataviz validator: distinguishable for colour-blind readers when all three
# lines are on screen). Text uses ink colours, never the line colours.
SERIES = ["#257de0", "#f47230", "#00b894"]
INK, INK_2, LANE, AXIS, SURFACE = "#191919", "#666666", "#d4d4d4", "#c2c2c2", "#ffffff"

# Each panel: a title, a map window (lon_min, lon_max, lat_min, lat_max) and
# up to 3 routes, chosen by rule: the shortest route of (o, d) that crosses
# every passage in `require` and none in `avoid`.
MAP_PANELS = [
    {"title": "Shanghai → Rotterdam: shortest route and the long detours",
     "extent": (-180, 180, -60, 72),
     "routes": [("CN_E", "EU_N", set(), set()),
                ("CN_E", "EU_N", {"panama"}, set()),
                ("CN_E", "EU_N", {"south_africa", "malacca"}, set())]},
    {"title": "Shanghai → Rotterdam via Suez: three exits from Asia",
     "extent": (88, 132, -14, 34),
     "routes": [("CN_E", "EU_N", {"malacca"}, set()),
                ("CN_E", "EU_N", {"sunda", "suez"}, set()),
                ("CN_E", "EU_N", {"suez"}, {"malacca", "sunda"})]},
    {"title": "Sanity checks: ports inside / outside Hormuz and in the Red Sea",
     "extent": (-15, 125, -12, 60),
     "routes": [("GULF", "EU_N", set(), set()),
                ("OMAN", "IN_W", set(), set()),
                ("REDSEA", "CN_E", set(), set())]},
    {"title": "Sanity checks: Black Sea and Caribbean ports",
     "extent": (-125, 45, -2, 60),
     "routes": [("BLACK", "MED_W", set(), set()),
                ("CARIB", "US_W", set(), set()),
                ("CARIB", "EU_N", set(), set())]},
]
# Label placement fixes where names would collide (cartographic nudges):
PORT_LABEL_LEFT = {"GULF", "REDSEA"}  # port name to the LEFT of the dot (Jebel Ali / Fujairah / Jeddah)
LABEL_ABOVE = {"BLACK"}                # port name above the dot (default: below)
LABEL_BELOW = {"bosporus"}             # chokepoint name below the ring (default: above)
SHORT_NAMES = {"suez": "Suez", "panama": "Panama", "bosporus": "Bosporus",
               "babalmandab": "Bab-el-Mandeb", "malacca": "Malacca", "ormuz": "Hormuz",
               "south_africa": "Cape of Good Hope", "gibraltar": "Gibraltar",
               "sunda": "Sunda", "dardanelles": "Dardanelles",
               "chili": "Cape Horn / Magellan (searoute chili)"}


def pick_route(menu: list, require: set, avoid: set) -> tuple:
    """(route_id, route): the shortest route crossing all of `require`, none of `avoid`."""
    for route_id, route in enumerate(menu):  # menu is sorted, shortest first
        passages = set(route["passages"])
        if require <= passages and not (avoid & passages):
            return route_id, route
    raise RuntimeError(f"No route crossing {require} and avoiding {avoid}")


def unwrap_longitudes(coords: list) -> list:
    """Make longitudes continuous (no jump of 360 degrees between two points)."""
    out = [list(coords[0])]
    for lon, lat in coords[1:]:
        previous = out[-1][0]
        lon += 360 * round((previous - lon) / 360)
        out.append([lon, lat])
    return out


def densify(coords: list, step_deg: float = 1.0) -> list:
    """Add points so that consecutive points are at most `step_deg` apart."""
    out = [coords[0]]
    for (x0, y0), (x1, y1) in zip(coords[:-1], coords[1:]):
        n = max(1, int(np.ceil(max(abs(x1 - x0), abs(y1 - y0)) / step_deg)))
        out.extend([x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n] for k in range(1, n + 1))
    return out


def map_pieces(coords: list) -> list:
    """
    Pieces of a route ready to draw on a -180..180 map: longitudes wrapped
    into [-180, 180) and the line cut where it crosses the 180-degree meridian
    (otherwise matplotlib would draw a line across the whole map).
    """
    pieces, current = [], []
    for lon, lat in densify(unwrap_longitudes(coords)):
        lon = (lon + 180) % 360 - 180
        if current and abs(lon - current[-1][0]) > 180:
            pieces.append(current)
            current = []
        current.append((lon, lat))
    pieces.append(current)
    return [np.array(p) for p in pieces if len(p) > 1]


def label_point(own: np.ndarray, others: list, extent: tuple) -> tuple:
    """
    Where to write a route's number: the point of the route (inside the map
    window) that is farthest from all the other routes, so it is unambiguous.
    """
    lon0, lon1, lat0, lat1 = extent
    mx, my = 0.08 * (lon1 - lon0), 0.08 * (lat1 - lat0)  # keep labels away from the frame
    inside = own[(own[:, 0] > lon0 + mx) & (own[:, 0] < lon1 - mx) &
                 (own[:, 1] > lat0 + my) & (own[:, 1] < lat1 - my)]
    candidates = inside if len(inside) else own
    if not others:
        return tuple(candidates[len(candidates) // 2])
    other = np.vstack(others)
    distance = np.sqrt(((candidates[:, None, :] - other[None, :, :]) ** 2).sum(axis=2)).min(axis=1)
    return tuple(candidates[distance.argmax()])


def lane_segments() -> list:
    """All edges of searoute's lane network (grey background of the map)."""
    from searoute.searoute import get_graphs
    network, _ = get_graphs(None, None, "networkx")
    return [(u, v) for u, v in network.edges() if abs(u[0] - v[0]) < 180]


def draw_background(ax, lanes: list, points: dict, chokepoints: pd.DataFrame) -> None:
    """Lane network, region ports (grey dots) and PortWatch chokepoints (rings)."""
    ax.add_collection(LineCollection(lanes, colors=LANE, linewidths=0.4, zorder=1))
    lon_lat = np.array(list(points.values()))
    ax.scatter(lon_lat[:, 0], lon_lat[:, 1], s=9, color=INK_2, zorder=4, linewidths=0)
    ax.scatter(chokepoints["lon"], chokepoints["lat"], s=34, facecolor=SURFACE,
               edgecolor=INK, linewidths=1.0, zorder=5)


def label(ax, x, y, text, size=7.5, color=INK, **kwargs):
    """Text with a thin white halo so it stays readable on top of lines."""
    ax.text(x, y, text, fontsize=size, color=color, zorder=7, clip_on=True,
            path_effects=[patheffects.withStroke(linewidth=2.5, foreground=SURFACE)], **kwargs)


def side_label(ax, lon, lat, text, extent, dy, left=False, **kwargs):
    """Write a name beside a point: to the right, or to the left near the right frame."""
    lon0, lon1 = extent[0], extent[1]
    gap = 0.012 * (lon1 - lon0)
    if left or lon > lon1 - 0.3 * (lon1 - lon0):
        label(ax, lon - gap, lat + dy, text, ha="right", **kwargs)
    else:
        label(ax, lon + gap, lat + dy, text, ha="left", **kwargs)


def legend_text(number: int, o: str, d: str, route_id: int, route: dict,
                regions: dict, same_pair: bool) -> str:
    """'1  Jebel Ali → Rotterdam · r0 · 6,262 nm · Hormuz, Suez' (pair omitted if shared)."""
    names = ", ".join(SHORT_NAMES.get(p, p) for p in route["passages"]) or "no passage crossed"
    pair = "" if same_pair else f"{regions[o]['port']} → {regions[d]['port']} · "
    return f"{number}  {pair}r{route_id} · {route['length_nm']:,.0f} nm · {names}"


def draw_panel(ax, panel: dict, menus: dict, regions: dict, chokepoints: pd.DataFrame,
               lanes: list, points: dict) -> None:
    """One map panel: background, up to 3 routes, numbered labels, legend."""
    draw_background(ax, lanes, points, chokepoints)
    chosen = []
    for o, d, require, avoid in panel["routes"]:
        route_id, route = pick_route(menus[(o, d)], require, avoid)
        chosen.append((o, d, route_id, route, map_pieces(route["coords"])))
    same_pair = len({(c[0], c[1]) for c in chosen}) == 1
    extent = panel["extent"]
    dy = 0.03 * (extent[3] - extent[2])

    crossed, ends = set(), set()
    for number, (o, d, route_id, route, pieces) in enumerate(chosen, start=1):
        color = SERIES[number - 1]
        stroke = [patheffects.Stroke(linewidth=4.0, foreground=SURFACE), patheffects.Normal()]
        for piece in pieces:  # route 1 on top where routes share a lane
            ax.plot(piece[:, 0], piece[:, 1], color=color, linewidth=2.0, zorder=3.5 - 0.1 * number,
                    solid_capstyle="round", solid_joinstyle="round", path_effects=stroke)
        others = [np.vstack(c[4]) for c in chosen if c is not chosen[number - 1]]
        x, y = label_point(np.vstack(pieces), others, extent)
        label(ax, x, y, str(number), size=9.5, weight="bold", ha="center", va="center")
        ax.plot([], [], color=color, linewidth=2.0,
                label=legend_text(number, o, d, route_id, route, regions, same_pair))
        crossed |= set(route["passages"])
        ends |= {o, d}

    for code in sorted(ends):
        lon, lat = points[code]
        side_label(ax, lon, lat, regions[code]["port"], extent, dy if code in LABEL_ABOVE else -dy,
                   left=code in PORT_LABEL_LEFT, size=8.5, color=INK, va="center")
    for row in chokepoints[chokepoints["passage"].isin(crossed)].itertuples():
        side_label(ax, row.lon, row.lat, SHORT_NAMES[row.passage], extent,
                   -dy if row.passage in LABEL_BELOW else dy,
                   color=INK_2, va="center")
    style_axes(ax, panel)


def style_axes(ax, panel: dict) -> None:
    """Map window, equal degrees on both axes, quiet frame, legend below."""
    lon0, lon1, lat0, lat1 = panel["extent"]
    ax.set_xlim(lon0, lon1)
    ax.set_ylim(lat0, lat1)
    ax.set_aspect("equal")
    ax.set_title(panel["title"], loc="left", fontsize=10.5, color=INK, pad=6)
    ax.tick_params(colors=INK_2, labelsize=7, length=2, width=0.6)
    ax.set_xlabel("longitude (degrees)", fontsize=7.5, color=INK_2)
    ax.set_ylabel("latitude (degrees)", fontsize=7.5, color=INK_2)
    for spine in ax.spines.values():
        spine.set_color(AXIS)
        spine.set_linewidth(0.6)
    # legend a fixed distance below the frame (borderaxespad counts font sizes)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 0), fontsize=8, frameon=False,
              labelcolor=INK_2, handlelength=2.2, borderaxespad=3.8)


def load_chokepoints(config: dict) -> pd.DataFrame:
    """
    PortWatch locations of the chokepoints that have a searoute passage name.
    A passage mapped to several PortWatch chokepoints (sunda: Sunda + Lombok)
    is drawn at the first one.
    """
    first_id = {passage: ids[0] for passage, ids in config["chokepoints"]["passage_to_portwatch"].items()}
    table = pd.read_csv(PROJECT_ROOT / config["paths"]["processed_dir"] / "chokepoints.csv")
    table = table[table["portid"].isin(first_id.values())].copy()
    table["passage"] = table["portid"].map({v: k for k, v in first_id.items()})
    return table[["passage", "portid", "portname", "lat", "lon"]]


def plot_route_check(config: dict, regions: dict, points: dict, always: frozenset) -> Path:
    """Draw the 4-panel route map and save it as outputs/figures/route_check.png."""
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    pairs = {(o, d) for panel in MAP_PANELS for o, d, _, _ in panel["routes"]}
    routing = config["routing"]
    menus = {(o, d): candidate_routes(points[o], points[d], always, routing["max_routes_per_pair"],
                                      extra_restrictions(o, d, routing))
             for o, d in pairs}
    chokepoints, lanes = load_chokepoints(config), lane_segments()

    # Two rows; in each row the panel widths follow the map windows' shapes,
    # so both maps of a row have the same height at equal degrees per inch.
    row_inches = [4.7, 4.1]  # map height + room for title (top) and legend (bottom)
    fig = plt.figure(figsize=(16, sum(row_inches)), facecolor=SURFACE)
    rows = fig.subfigures(2, 1, height_ratios=row_inches, hspace=0.0)
    for row, panels, inches in zip(rows, (MAP_PANELS[:2], MAP_PANELS[2:]), row_inches):
        shapes = [(p["extent"][1] - p["extent"][0]) / (p["extent"][3] - p["extent"][2])
                  for p in panels]
        axes = row.subplots(1, 2, width_ratios=shapes,
                            gridspec_kw={"wspace": 0.12, "bottom": 1.25 / inches,
                                         "top": 1 - 0.35 / inches})
        for ax, panel in zip(axes, panels):
            draw_panel(ax, panel, menus, regions, chokepoints, lanes, points)
    fig.text(0.05, 1.035, "Route check: candidate sea routes from searoute", ha="left",
             va="bottom", fontsize=15, color=INK)
    fig.text(0.05, 1.03, "Grey lines: searoute shipping-lane network.  Grey dots: the 28 region "
             "ports.  Rings: PortWatch chokepoints.  Bold numbers on the lines match the legends; "
             "where routes share a lane, route 1 is drawn on top.  Northwest Passage closed.  "
             "CARIB point shifted to 9.50 N, 79.95 W.", fontsize=9, color=INK_2, ha="left",
             va="top")
    out = PROJECT_ROOT / "outputs" / "figures" / "route_check.png"
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    sys.stdout.reconfigure(errors="replace")  # Windows consoles: never crash on a character
    config = load_yaml("config.yaml")
    regions = load_yaml(config["regions_file"])["regions"]
    routing = config["routing"]
    points = region_points(regions)
    always = frozenset(routing["always_restricted"])
    out = PROJECT_ROOT / config["paths"]["processed_dir"] / "routes.csv"

    if "--report-only" not in sys.argv:
        if not run_sanity_checks(routing["sanity_checks"], points, regions, always):
            raise SystemExit("\nA sanity check FAILED: stopping before generating routes.")
        print("\nAll sanity checks passed.")
        if "--checks-only" in sys.argv:
            return
        start = time.time()
        table = build_all_routes(points, always, routing)
        table.to_csv(out, index=False)
        print(f"\nWrote {len(table):,} routes to {out} in {time.time() - start:.0f} s "
              f"({len(_route_cache):,} distinct searoute calls)\n")

    table = pd.read_csv(out, keep_default_na=False)  # empty passages stay ""
    print_checkpoint(table, points)
    figure = plot_route_check(config, regions, points, always)
    print(f"\nMap saved to {figure}")


if __name__ == "__main__":
    main()
