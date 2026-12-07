"""Draw the README charts from saved result files (no strategy code is run).

Usage: pip install matplotlib && python -m checkpoint.charts   ->  checkpoint/final/charts/*.png
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / "checkpoint" / "final"
OUT = FINAL / "charts"

# Validated categorical pair (blue, orange) and diverging pair (blue, red) on a light surface.
SURFACE, INK, INK_2, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#e8e7e3", "#c9c8c2"
BLUE, ORANGE, RED, NEUTRAL = "#2a78d6", "#eb6834", "#e34948", "#f0efec"
PERCENT = FuncFormatter(lambda v, _: f"{v:.0f}%")

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.size": 10.5, "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlepad": 26, "axes.labelcolor": INK_2, "axes.edgecolor": AXIS, "text.color": INK,
    "xtick.color": INK_2, "ytick.color": INK_2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "lines.linewidth": 2,
})


def _save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=160)
    plt.close(fig)


def _subtitle(ax, text):
    ax.annotate(text, (0, 1), xycoords="axes fraction", xytext=(0, 8), textcoords="offset points",
                color=INK_2, fontsize=10, va="bottom")


def cumulative_active(full):
    full = full.sort_values("month")
    curve = 100 * ((1 + full.active_net).cumprod() - 1)
    split = pd.Timestamp("2014-12-31")
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.axvspan(split, full.month.max(), color=NEUTRAL, zorder=0)
    ax.axhline(0, color=AXIS, linewidth=1)
    ax.plot(full.month, curve, color=BLUE)
    ax.yaxis.set_major_formatter(PERCENT)
    ax.set_title("Cumulative net active return vs the benchmark, $1bn")
    peak = curve.loc[full.month <= split].iloc[-1]
    _subtitle(ax, f"After trading costs. +{peak:.0f}% by Dec 2014 (development), +{curve.iloc[-1]:.0f}% by Dec 2020 "
                  "after the validation years.")
    ax.text(pd.Timestamp("2001-06-30"), -4, "Development: strategy chosen here", color=INK_2, va="top")
    ax.text(pd.Timestamp("2015-04-30"), -4, "Validation: run once", color=INK_2, va="top")
    ax.set_ylim(-12, curve.max() * 1.08)
    _save(fig, "cumulative_active.png")


def road_to_dollars(road):
    steps = ["Paper long-short", "Long-only, before costs", "After costs"]
    cols = ["paper_long_short_pa", "long_only_gross_active_pa", "net_active_pa"]
    dev = 100 * road.set_index("period").loc["development_2001_2014", cols].to_numpy(dtype=float)
    val = 100 * road.set_index("period").loc["validation_2015_2020", cols].to_numpy(dtype=float)
    usd = road.set_index("period")["net_active_usd_pa_on_1bn"] / 1e6
    x = np.arange(len(steps))
    width = 0.36
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.axhline(0, color=AXIS, linewidth=1)
    for offset, values, color, label in [(-width / 2, dev, BLUE, "Development 2001–2014"),
                                         (width / 2, val, ORANGE, "Validation 2015–2020")]:
        bars = ax.bar(x + offset, values, width, color=color, label=label, edgecolor=SURFACE, linewidth=2)
        for bar, value in zip(bars, values):
            ax.annotate(f"{value:+.1f}%", (bar.get_x() + bar.get_width() / 2, value),
                        xytext=(0, 4 if value >= 0 else -14), textcoords="offset points", ha="center", color=INK)
    ax.set_xticks(x, steps)
    ax.yaxis.set_major_formatter(PERCENT)
    ax.set_ylim(min(0, dev.min(), val.min()) - 1.5, max(dev.max(), val.max()) * 1.12)
    ax.set_title("Road from paper return to dollars, % a year")
    _subtitle(ax, f"On $1bn: {usd['development_2001_2014']:+.0f}m a year in development, "
                  f"{usd['validation_2015_2020']:+.0f}m a year in validation.")
    ax.legend(loc="upper right")
    ax.grid(axis="x", visible=False)
    _save(fig, "road_to_dollars.png")


def risk(full, ceiling):
    year = full.month.dt.year
    stats = pd.DataFrame({
        "predicted": 100 * full.groupby(year).predicted_te_annual.mean(),
        "realized": 100 * full.groupby(year).active_gross.std(ddof=1) * np.sqrt(12),
    })
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.axhline(5, color=INK_2, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(stats.index[0] - 0.3, 5.1, "Mandate ≈ 5%", color=INK_2, va="bottom")
    ax.axvspan(2014.5, stats.index[-1] + 0.5, color=NEUTRAL, zorder=0)
    ax.plot(stats.index, stats.predicted, color=BLUE, marker="o", markersize=5, label="Predicted (risk model)")
    ax.plot(stats.index, stats.realized, color=ORANGE, marker="o", markersize=5, label="Realized")
    ax.yaxis.set_major_formatter(PERCENT)
    ax.set_ylim(0, max(9, stats.to_numpy().max() + 0.5))
    ax.set_xticks(stats.index[::2])
    ax.set_title("Tracking error by year: predicted vs realized")
    _subtitle(ax, f"Ceiling {100 * ceiling:.1f}% on the predicted value; shaded years are validation. "
                  "The risk-model correction starts in 2002.")
    ax.legend(loc="upper right")
    _save(fig, "tracking_error.png")


def capacity(table):
    size = table.aum_usd / 1e9
    dollars = table.net_active_usd_pa / 1e6
    fig, ax = plt.subplots(figsize=(9, 4.4))
    over = table.months_owning_over_5pct_of_a_company > 0
    if over.any():
        ax.axvspan(size[over].min() / 1.25, size.max() * 1.25, color=NEUTRAL, zorder=0)
        ax.text(size[over].min(), dollars.min(), "Would own > 5% of\na company in some months",
                color=INK_2, va="bottom")
    ax.plot(size, dollars, color=BLUE, marker="o", markersize=6)
    for s, d, r in zip(size, dollars, 100 * table.active_net_pa):
        if s in (1, 5, 100):
            text = f"${d:,.0f}m a year ({r:.1f}% net)" if s == 100 else f"${d:,.0f}m a year\n({r:.1f}% net)"
            ax.annotate(text, (s, d), xytext=(-10, 6), textcoords="offset points", ha="right", color=INK)
    ax.set_ylim(dollars.min() / 1.4, dollars.max() * 1.6)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:g}bn"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:,.0f}m"))
    ax.set_title("Capacity: net active dollars a year by fund size")
    _subtitle(ax, "Development years. Costs never overtake gains under the supplied cost model; "
                  "ownership is the binding limit.")
    _save(fig, "capacity.png")


def signals(summary):
    names = {"asset_growth_yoy": "Asset growth\n(low is better)", "cash_flow_yield": "Cash-flow yield",
             "forward_earnings_yield": "Forward earnings\nyield"}
    order = list(names)
    dev = summary.loc[summary.period.eq("development_2001_2014")].set_index("signal").spread_hac_t.reindex(order)
    val = summary.loc[summary.period.eq("validation_2015_2020")].set_index("signal").spread_hac_t.reindex(order)
    x = np.arange(len(order))
    width = 0.36
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.axhline(0, color=AXIS, linewidth=1)
    ax.axhline(3, color=INK_2, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(x[-1] + 0.45, 3.08, "Pass bar t = 3", color=INK_2, ha="right", va="bottom")
    for offset, values, color, label in [(-width / 2, dev, BLUE, "Development 2001–2014"),
                                         (width / 2, val, ORANGE, "Validation 2015–2020")]:
        bars = ax.bar(x + offset, values, width, color=color, label=label, edgecolor=SURFACE, linewidth=2)
        for bar, value in zip(bars, values):
            ax.annotate(f"{value:+.1f}", (bar.get_x() + bar.get_width() / 2, value),
                        xytext=(0, 4 if value >= 0 else -14), textcoords="offset points", ha="center", color=INK)
    ax.set_xticks(x, [names[s] for s in order])
    ax.set_ylim(min(0, dev.min(), val.min()) - 1, max(dev.max(), val.max()) * 1.15)
    ax.set_ylabel("t-statistic of top − bottom quintile spread")
    ax.set_title("The three signals: research vs validation")
    _subtitle(ax, "Registered protocol, unchanged: monthly quintile spread, six-lag HAC t-statistic.")
    ax.legend(loc="upper right")
    ax.grid(axis="x", visible=False)
    _save(fig, "signal_validation.png")


def attribution(summary):
    parts = [("Sectors", "sectors"), ("Market beta", "beta"), ("Size", "size"), ("Value", "value"),
             ("Momentum", "momentum"), ("Selection beyond factors", "selection"), ("Trading costs", "cost")]
    values = [round(100 * summary["contributions"][key]["annual"], 2) + 0.0 for _, key in parts]
    labels = [label for label, _ in parts]
    fig, ax = plt.subplots(figsize=(9, 4.4))
    y = np.arange(len(parts))[::-1]
    ax.axvline(0, color=AXIS, linewidth=1)
    ax.barh(y, values, height=0.55, color=[BLUE if v >= 0 else RED for v in values], edgecolor=SURFACE, linewidth=2)
    for yy, value in zip(y, values):
        ax.annotate(f"{value:+.2f}%", (value, yy), xytext=(6 if value >= 0 else -6, 0), textcoords="offset points",
                    ha="left" if value >= 0 else "right", va="center", color=INK)
    ax.set_yticks(y, labels)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.set_xlim(min(values) - 1, max(values) + 1.2)
    ax.grid(axis="y", visible=False)
    ax.set_title("Where the development active return came from, % a year")
    _subtitle(ax, f"Final strategy, 2001–2014. Net active {100 * summary['active_net_annual']:.2f}% "
                  "= the bars added up.")
    _save(fig, "attribution.png")


def main():
    from checkpoint_risk.portfolio import TE_ANNUAL

    full = pd.read_csv(FINAL / "full_2001_2020_monthly.csv", parse_dates=["rebalance_date", "month"])
    cumulative_active(full)
    road_to_dollars(pd.read_csv(FINAL / "road_to_dollars.csv"))
    risk(full, TE_ANNUAL)
    capacity(pd.read_csv(FINAL / "capacity.csv").sort_values("aum_usd"))
    signals(pd.read_csv(ROOT / "signal_research" / "results" / "validation" / "summary.csv"))
    attribution(json.loads((ROOT / "checkpoint" / "results" / "attribution" / "attribution_summary.json").read_text()))
    print("\n".join(sorted(str(p.relative_to(ROOT)) for p in OUT.glob("*.png"))))


if __name__ == "__main__":
    main()
