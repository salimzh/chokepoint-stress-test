"""
Shared look of the figures, and a label placer that avoids collisions.

All figures use the same inks and one blue for the main series; a second
series (e.g. "observed" next to "model") uses a neutral gray, so the reader's
eye goes to the model first. Colours never carry identity alone: every
series also has a legend entry or a direct label.
"""

import matplotlib

matplotlib.use("Agg")  # draw to files only (no window), also on machines without a screen
import matplotlib.pyplot as plt
from matplotlib.text import Text
from matplotlib.transforms import Bbox

INK, INK_2, AXIS, GRID = "#191919", "#666666", "#c2c2c2", "#eeeeee"
BLUE = "#257de0"        # model results
GRAY = "#9a9a9a"        # observed data, next to model results
# Categorical slots in FIXED order (one per chokepoint, never re-ordered by rank). Checked for
# colour-blind separation with the dataviz validator: all checks pass on white; four slots are
# below 3:1 contrast, so every series also gets a direct label and its numbers are in a table.
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]

# Where to try a label, as (dx, dy) in points from its dot and the horizontal alignment.
# First right, left, above and below the dot; then further away in the four diagonal
# directions (those get a thin leader line back to the dot).
CANDIDATES = [(8, 0, "left"), (-8, 0, "right"), (0, 13, "center"), (0, -13, "center")] + [
    (sx * dx, sy * dy, "left" if sx > 0 else "right")
    for dx, dy in [(18, 14), (28, 24), (40, 34), (55, 46), (70, 60), (90, 75)]
    for sx, sy in [(1, 1), (1, -1), (-1, 1), (-1, -1)]]


def style(fig_width: float, fig_height: float) -> tuple:
    """A new figure with the project's font, and its axes."""
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    return plt.subplots(figsize=(fig_width, fig_height))


def finish(ax, title: str, xlabel: str = "", ylabel: str = "") -> None:
    """Recessive grid and axes, gray labels, title on the left."""
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    ax.set_xlabel(xlabel, color=INK_2)
    ax.set_ylabel(ylabel, color=INK_2)
    ax.grid(color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK_2, labelsize=8)
    for spine in ax.spines.values():
        spine.set_color(AXIS)


def save(fig, path) -> None:
    """Write the figure as a PNG on white and close it."""
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def dot_box(ax, x: float, y: float, radius_points: float) -> Bbox:
    """The square around a dot, in screen units (pixels)."""
    cx, cy = ax.transData.transform((x, y))
    r = radius_points * ax.figure.dpi / 72
    return Bbox([[cx - r, cy - r], [cx + r, cy + r]])


def place_labels(ax, points: list, texts: list, avoid: list = (), radius_points: float = 6) -> None:
    """
    Write texts[i] near points[i] (data units) without overlapping another label,
    any dot, or a box in `avoid` (e.g. the legend), and inside the axes.
    For each label the CANDIDATES are tried in order and the first free one is kept;
    a label placed away from its dot gets a thin gray line back to it.
    Labels of crowded dots are placed first, so they get the closest free spots.
    """
    fig = ax.figure
    fig.canvas.draw()  # fix the layout, so data -> pixel conversion is final
    renderer = fig.canvas.get_renderer()
    frame = ax.get_window_extent(renderer)
    dots = [dot_box(ax, x, y, radius_points) for x, y in points]
    taken = list(avoid) + dots

    def crowding(i):
        return sum(dots[i].padded(40).overlaps(other) for other in dots)

    for i in sorted(range(len(points)), key=crowding, reverse=True):
        for dx, dy, align in CANDIDATES:
            leader = abs(dx) > 12 or abs(dy) > 14
            label = ax.annotate(texts[i], points[i], xytext=(dx, dy), textcoords="offset points",
                                ha=align, va="center", fontsize=8, color=INK, zorder=5,
                                bbox=dict(boxstyle="square,pad=0.15", facecolor="white", edgecolor="none"),
                                arrowprops=dict(arrowstyle="-", color=AXIS, lw=0.8, shrinkA=1, shrinkB=5)
                                if leader else None)
            label.update_positions(renderer)  # move the text to its offset before measuring it
            box = Text.get_window_extent(label, renderer)  # the text only, not the leader line
            inside = frame.contains(box.x0, box.y0) and frame.contains(box.x1, box.y1)
            if inside and not any(box.padded(2).overlaps(other) for other in taken):
                taken.append(box)
                break
            label.remove()
        else:  # no free spot: put it right of the dot anyway
            ax.annotate(texts[i], points[i], xytext=(8, 0), textcoords="offset points",
                        va="center", fontsize=8, color=INK, zorder=5)
