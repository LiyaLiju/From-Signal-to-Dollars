"""Rebuild the offline lesson data from the project's fixed development snapshot."""

import gzip
import json
import sys
from pathlib import Path

COURSE = Path(__file__).resolve().parents[1]
ROOT = COURSE.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from checkpoint.source import load_inputs
from checkpoint_alpha import CheckpointAlpha, SIGNALS, _standardize
from data.cost_model import half_spread_bp, one_way_cost_bp


def records(frame):
    return json.loads(frame.to_json(orient="records", double_precision=12))


def signal_rows():
    trials = pd.read_csv(ROOT / "signal_research/trials.csv")
    results = pd.read_csv(ROOT / "signal_research/results/summary.csv")
    return records(trials.merge(results, on=["trial", "signal"], validate="one_to_one"))


def build():
    data = load_inputs(ROOT / "data")
    monthly = pd.read_csv(ROOT / "checkpoint/results/monthly.csv")
    summary = json.loads((ROOT / "checkpoint/results/summary.json").read_text())
    assert monthly.month.tolist()[::167] == ["2001-01-31", "2014-12-31"]
    assert len(monthly) == 168

    year = data["returns"].query("company_id == 'C0001'").copy()
    year = year[year.date.dt.year.eq(2001)].merge(data["benchmark_returns"], on="date")
    year["month"] = year.date.dt.strftime("%Y-%m-%d")
    assert len(year) == 12
    filings = data["fundamentals"].query("company_id == 'C0001'").copy()
    filings = filings[filings.fiscal_period_end.between("2000-09-30", "2001-03-31")]
    for col in ("fiscal_period_end", "report_date"):
        filings[col] = filings[col].dt.strftime("%Y-%m-%d")

    first = pd.Timestamp(monthly.iloc[0].rebalance_date)
    alpha = CheckpointAlpha().forecast(data, first)
    for col in SIGNALS:
        alpha["z_" + col] = alpha[col].pipe(_standardize) * (
            -1 if col == "asset_growth_yoy" else 1
        )
    with gzip.open(ROOT / "checkpoint/results/holdings.csv.gz", "rt") as file:
        ledger = pd.read_csv(file)
    first_book = ledger[ledger.month.eq(monthly.iloc[0].month)].set_index("company_id")
    liquid = (
        data["liquidity"].loc[data["liquidity"].date.eq(first)].set_index("company_id")
    )
    book = first_book.join(alpha).join(liquid[["adv_usd_m"]]).sort_index()
    # Several real names with different implemented weights, chosen deterministically.
    ordered = book.sort_values("weight")
    examples = ordered.iloc[[0, 249, 374, 449, 489, 499]].copy().reset_index()
    assert np.allclose(examples.alpha, 0.03 * examples.volatility * examples.score)

    sector = ledger.merge(
        data["sectors"][["company_id", "sector"]], validate="many_to_one"
    )
    sector["contribution"] = (
        sector.weight - sector.benchmark_weight
    ) * sector.total_return
    groups = sector.pivot_table(
        index="month", columns="sector", values="contribution", aggfunc="sum"
    )
    assert np.allclose(
        groups.sum(axis=1), monthly.set_index("month").active_gross, atol=1e-10
    )
    aums = np.arange(0.25, 4.01, 0.25)
    trades = 0.005 * aums * 1e9
    spread = float(half_spread_bp(10000, 2010))
    bps = one_way_cost_bp(trades, 25, 0.015, 10000, 2010)
    costs = pd.DataFrame(
        dict(
            aum=aums,
            trade_m=trades / 1e6,
            participation=trades / 25e6,
            spread=spread,
            impact=bps - spread,
            cost=bps,
            dollars=trades * bps / 1e4,
        )
    )
    return dict(
        returns=records(year[["month", "ret", "bench_ret"]]),
        filings=records(filings[["fiscal_period_end", "report_date", "total_assets"]]),
        signals=signal_rows(),
        names=records(examples),
        months=records(monthly),
        summary=summary,
        sectors=records(groups.reset_index()),
        costs=records(costs),
    )


if __name__ == "__main__":
    dest = COURSE / "assets/data.js"
    dest.write_text(
        "window.COURSE_DATA = "
        + json.dumps(build(), separators=(",", ":"), allow_nan=False)
        + ";\n"
    )
