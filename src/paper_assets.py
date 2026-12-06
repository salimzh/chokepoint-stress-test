"""
Phase 6: the final figures and tables (SPEC.md §8, "paper assets").

This script solves nothing. It only reads tables that the other scripts wrote to
outputs/tables/ and draws them again in their final form:

Figures (outputs/figures/)
    closure_decomposition.png  the social cost of every closure, split into rerouting and net lost
                               trade (Model F, the main model), with Model S as a robustness marker
    incidence_top.png          the countries hit hardest (cost as % of GDP) when Hormuz or the
                               Bosporus is closed
    model_s_validation.png     validations A and B: observed change vs Model F and Model S
    central_asia.png           Central Asia's cost (% of GDP) in the Phase 4c scenarios, with and
                               without the 2027 policy capacities

Tables (outputs/tables/)
    final_closures.csv         one row per closure: Model F (main) and Model S (robustness)
    final_validation.csv       one row per validation and compared passage: observed, Model F, Model S

Run from the project folder (after src/scenarios.py, src/central_asia.py and src/switching.py):
    python src/paper_assets.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import plotting
from plotting import BLUE, CATEGORICAL, GRAY, INK, INK_2

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES = PROJECT_ROOT / "outputs" / "tables"
FIGURES = PROJECT_ROOT / "outputs" / "figures"
ORANGE = CATEGORICAL[1]     # second categorical slot, always the second series

PASSAGES = {"suez": "Suez", "south_africa": "Cape of Good Hope", "se_asian_straits": "Southeast Asian straits"}
VALIDATIONS = {"A: Red Sea 2024": "A: Red Sea 2024",
               "B: Hormuz 2026": "B, stage 1: Hormuz 2026 (Mar–Jul)",
               "B: Hormuz + Bab-el-Mandeb 2026": "B, stage 2: Hormuz + Bab-el-Mandeb 2026 (Jul–Nov)"}


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / name)


def panels(rows: int, columns: int, width: float, height: float, **options) -> tuple:
    """A figure with several panels, in the project's font."""
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    return plt.subplots(rows, columns, figsize=(width, height), **options)


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------
def final_closures() -> pd.DataFrame:
    """Every closure and combined scenario: Model F (main) next to Model S (robustness)."""
    both = read("switching_closures.csv")
    both = both[both["scenario"] != "Malacca alone"]          # the same as closing Malacca
    table = pd.DataFrame({
        "scenario": both["scenario"],
        "d_social_bn": both["F_d_social_bn"], "rerouting_bn": both["F_rerouting_bn"],
        "net_lost_trade_bn": both["F_net_lost_trade_bn"], "lost_trade_share": both["F_substitutability_index"],
        "classification": both["F_classification"], "borderline": both["F_borderline"],
        "index_clipped": both["F_index_clipped"], "unserved_Mt": both["F_unserved_Mt"],
        "model_s_d_social_bn": both["S_d_social_bn"], "model_s_lost_trade_share": both["S_substitutability_index"],
        "model_s_classification": both["S_classification"], "model_s_borderline": both["S_borderline"]})
    return table.sort_values("d_social_bn", ascending=False).reset_index(drop=True)


def final_validation() -> pd.DataFrame:
    """Validations A and B on the compared (uncapped) passages: observed vs Model F and Model S."""
    rows = read("switching_validation.csv")
    rows = rows[~rows["capped"].astype(bool) & rows["passage"].isin(PASSAGES)]
    return pd.DataFrame({
        "validation": rows["validation"], "passage": rows["passage"].map(PASSAGES),
        "observed_vs_2019_23_pct": rows["observed_change_vs_pre_crisis_pct"],
        "observed_vs_jan_oct_2023_pct": rows["observed_change_vs_jan_oct_2023_pct"],
        "model_f_pct": rows["F_change_pct"], "model_s_pct": rows["S_change_pct"]}).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def closure_figure(table: pd.DataFrame) -> None:
    """Horizontal stacked bars: rerouting + net lost trade = change in social cost (Model F)."""
    fig, ax = plotting.style(9.5, 5.2)
    y = np.arange(len(table))[::-1]                          # largest at the top
    rerouting = table["rerouting_bn"].clip(lower=0)
    lost = table["net_lost_trade_bn"].clip(lower=0)
    ax.barh(y, rerouting, height=0.6, color=BLUE, edgecolor="white", linewidth=1, label="Rerouting cost")
    ax.barh(y, lost, left=rerouting, height=0.6, color=ORANGE, edgecolor="white", linewidth=1,
            label="Net lost trade")
    ax.scatter(table["model_s_d_social_bn"], y, marker="D", s=22, facecolor="white", edgecolor=INK, linewidth=1,
               zorder=3, label="Model S, total (robustness check)")
    for yi, row in zip(y, table.itertuples()):
        flag = ", borderline" if row.borderline else ""
        text = f"{row.d_social_bn:,.1f} bn · {100 * row.lost_trade_share:.0f}% lost trade · {row.classification}{flag}"
        ax.text(max(row.d_social_bn, row.model_s_d_social_bn) + 8, yi, text, va="center", fontsize=8, color=INK)
    ax.set_yticks(y, table["scenario"])
    ax.set_xlim(0, table["d_social_bn"].max() * 1.6)
    plotting.finish(ax, "Closing a chokepoint for a year: change in social cost (Model F, 2024 trade)",
                    xlabel="bn USD per year (real resource cost + lost trade; tolls are transfers)")
    ax.grid(axis="y", visible=False)
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles[1:] + handles[:1], labels[1:] + labels[:1], loc="lower right", frameon=False, fontsize=8)
    ax.text(0, -0.16, "Lost-trade share = net lost trade / change in social cost; non-substitutable above 50% "
                      "(borderline 45–55%). Model S lets crude-oil importers switch suppliers.",
            transform=ax.transAxes, fontsize=7.5, color=INK_2)
    plotting.save(fig, FIGURES / "closure_decomposition.png")


def incidence_figure() -> None:
    """Two panels: the 12 countries with the highest cost (% of GDP), Hormuz closed and Bosporus closed."""
    hit = read("incidence.csv")
    fig, axes = panels(1, 2, 10, 4.6)
    for ax, scenario in zip(axes, ["Hormuz", "Bosporus"]):
        top = hit[hit["scenario"] == scenario].nlargest(12, "cost_pct_gdp")[::-1]
        ax.barh(top["country"], top["cost_pct_gdp"], height=0.6, color=BLUE)
        for yi, value in enumerate(top["cost_pct_gdp"]):
            ax.text(value + top["cost_pct_gdp"].max() * 0.02, yi, f"{value:.1f}%", va="center", fontsize=8, color=INK)
        ax.set_xlim(0, top["cost_pct_gdp"].max() * 1.18)
        plotting.finish(ax, f"{scenario} closed", xlabel="cost, % of GDP")
        ax.grid(axis="y", visible=False)
    fig.suptitle("Countries hit hardest by a one-year closure (Model F; each pair's cost shared 50/50 "
                 "between exporters and importers)", x=0.01, ha="left", fontsize=10, color=INK)
    fig.tight_layout()
    plotting.save(fig, FIGURES / "incidence_top.png")


def validation_figure(table: pd.DataFrame) -> None:
    """One panel per validation window: observed (two references), Model F and Model S at each passage."""
    fig, axes = panels(3, 1, 9, 9.5, sharex=True)
    series = [("model_f_pct", "Model F (main)", dict(color=BLUE)),
              ("model_s_pct", "Model S (supplier switching for crude, robustness)", dict(color=ORANGE)),
              ("observed_vs_2019_23_pct", "Observed vs 2019-01 to 2023-10 mean", dict(color=GRAY)),
              ("observed_vs_jan_oct_2023_pct", "Observed vs Jan–Oct 2023",
               dict(color="#d9d9d9", hatch="////", edgecolor="#9a9a9a", linewidth=0))]
    height = 0.2
    for ax, (key, title) in zip(axes, VALIDATIONS.items()):
        rows = table[table["validation"] == key].set_index("passage").reindex(list(PASSAGES.values()))
        y = np.arange(len(rows))[::-1]
        for n, (column, label, look) in enumerate(series):
            yy = y + (1.5 - n) * height
            ax.barh(yy, rows[column], height=height, label=label, **look)
            for yi, value in zip(yy, rows[column]):
                text = f"{value:+.1f}%" if abs(value) < 1 else f"{value:+.0f}%"
                ax.text(value + (2 if value >= 0 else -2), yi, text, va="center", fontsize=7,
                        ha="left" if value >= 0 else "right", color=INK)
        ax.axvline(0, color="#c2c2c2", lw=0.8)
        ax.set_yticks(y, rows.index)
        ax.set_xlim(-80, 125)
        plotting.finish(ax, title, xlabel="change in annual tonnes (%)" if ax is axes[-1] else "")
        ax.grid(axis="y", visible=False)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, frameon=False, fontsize=8)
    fig.suptitle("Out-of-sample validation at the uncapped passages", x=0.01, ha="left", fontsize=11, color=INK)
    fig.tight_layout(rect=(0, 0.05, 1, 0.98))
    plotting.save(fig, FIGURES / "model_s_validation.png")


def central_asia_figure() -> None:
    """Central Asia's cost (% of GDP) per scenario, with today's gateways and with the 2027 policy capacities."""
    ca = read("ca_scenarios.csv").set_index("scenario")["ca5_total_pct_gdp"]
    names = {"S2": "S2 Bosporus closed", "S3": "S3 Russian rail restricted", "S4": "S4 Hormuz closed",
             "S5": "S5 2026 levels + rail", "S5-full": "S5-full Hormuz + Bab-el-Mandeb\nclosed, Bosporus open + rail"}
    today = [ca[next(s for s in ca.index if s.split(" ")[0] == key)] for key in names]
    policy = [ca[next(s for s in ca.index if s.split(" ")[0] == "S6." + key[1:])] for key in names]
    fig, ax = plotting.style(8.5, 4.2)
    y = np.arange(len(names))[::-1]
    ax.barh(y + 0.17, today, height=0.32, color=BLUE, label="Gateways today")
    ax.barh(y - 0.17, policy, height=0.32, color=ORANGE,
            label="2027 policy capacities (Middle Corridor 10 Mt, Kazakh BTC 7 Mt)")
    for yy, values in [(y + 0.17, today), (y - 0.17, policy)]:
        for yi, value in zip(yy, values):
            ax.text(value + 0.02, yi, f"{value:.2f}%", va="center", fontsize=8, color=INK)
    ax.set_yticks(y, list(names.values()))
    ax.set_xlim(0, max(today) * 1.2)
    plotting.finish(ax, "Cost to Central Asia (5 countries), % of their GDP (Model F)", xlabel="% of GDP")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    plotting.save(fig, FIGURES / "central_asia.png")


def main() -> None:
    closures, validation = final_closures(), final_validation()
    closures.to_csv(TABLES / "final_closures.csv", index=False)
    validation.to_csv(TABLES / "final_validation.csv", index=False)
    closure_figure(closures)
    incidence_figure()
    validation_figure(validation)
    central_asia_figure()
    print(closures.round(2).to_string(index=False))
    print(validation.round(1).to_string(index=False))
    print(f"\nWrote final_*.csv to {TABLES} and four figures to {FIGURES}")


if __name__ == "__main__":
    main()
