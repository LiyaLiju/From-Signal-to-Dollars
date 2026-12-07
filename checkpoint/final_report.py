"""Final-stage numbers: the one-time 2015-2020 validation, a sealed-test rehearsal, capacity
and the road from paper returns to dollars.

Usage, from the repository root:
    python -m checkpoint.final_report validate     # once, with the final strategy (opens 2015-2020)
    python -m checkpoint.final_report capacity --aum 5e9   # 2001-2014 development data only
    python -m checkpoint.final_report summarize    # combine saved runs into final/summary.json

validate
    Runs the unchanged instructor engine (fp_engine.run_backtest) on all released data:
    1. one continuous run, rebalancing 2000-12-31 to 2020-11-30 (returns Jan 2001-Dec 2020),
       split into development (2001-2014) and validation (2015-2020) months;
    2. a fresh-start rehearsal from 2014-12-31: a new strategy module starting from benchmark
       weights, as the sealed test will start at the end of 2020.
    It records the strategy's diagnostics and composite score each month. The paper long-short
    return is the equal-weighted top-minus-bottom quintile of that score over the next month.

capacity
    Runs the development sample (2001-2014, checkpoint.source.load_inputs) at the given fund
    size. The optimizer's own fund size (checkpoint_risk.portfolio.AUM_M) is set to match, so
    the 20%-of-ADV trade limit and its cost estimates scale with the fund. The engine charges
    trading costs but does not limit how much of a company the fund owns, so each month also
    records the largest share of any company held (position / market cap).

Outputs go to checkpoint/final/.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import fp_engine

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "checkpoint" / "final"
FIRST, LAST_DEV, LAST = pd.Timestamp("2000-12-31"), pd.Timestamp("2014-11-30"), pd.Timestamp("2020-11-30")
DIAGNOSTICS = ("predicted_te_annual", "raw_predicted_te_annual", "risk_scale", "transfer_coefficient",
               "fallback", "liquidity_repair")
CAPACITY_AUM = (0.25e9, 0.5e9, 1e9, 2e9, 5e9, 10e9, 20e9, 50e9)


def paper_long_short(scores, returns):
    """Equal-weighted top-minus-bottom quintile of the decision score over the next month."""
    rows = []
    for date, score in scores.groupby("rebalance_date"):
        month = date + pd.offsets.MonthEnd(1)
        score = score.set_index("company_id")["score"].dropna()
        nxt = returns.loc[returns.date.eq(month)].set_index("company_id")["ret"].reindex(score.index)
        valid = nxt.notna()
        score, nxt = score[valid], nxt[valid]
        low, high = score.quantile([0.2, 0.8])
        top, bottom = nxt[score >= high], nxt[score <= low]
        rows.append({"rebalance_date": date, "month": month, "paper_top": top.mean(),
                     "paper_bottom": bottom.mean(), "paper_long_short": top.mean() - bottom.mean()})
    return pd.DataFrame(rows)


def _run(data, first, last, aum=1e9):
    """Run the engine with a fresh strategy module, recording diagnostics and scores."""
    build = fp_engine.load_strategy(ROOT / "strategy.py")
    module = build.__globals__
    original = module["_alpha"].forecast
    scores, diagnostics = [], []

    def forecast(snapshot, date):
        result = original(snapshot, date)
        scores.append(pd.DataFrame({"rebalance_date": pd.Timestamp(date), "company_id": result.index,
                                    "score": result["score"].to_numpy()}))
        return result

    module["_alpha"].forecast = forecast

    def capture(snapshot, date, current):
        weights = build(snapshot, date, current)
        found = module["last_diagnostics"]()
        caps = snapshot["market_cap"].loc[snapshot["market_cap"].date.eq(date)].set_index("company_id")["market_cap"]
        # Share of each company the fund would own (market cap is in $ millions).
        owned = (weights[weights > 1e-12] * aum / (caps.reindex(weights.index[weights > 1e-12]) * 1e6)).dropna()
        diagnostics.append({"rebalance_date": pd.Timestamp(date), **{k: found.get(k, np.nan) for k in DIAGNOSTICS},
                            "max_ownership": float(owned.max()) if len(owned) else np.nan,
                            "holdings_over_5pct_owned": int((owned > 0.05).sum())})
        return weights

    monthly, summary = fp_engine.run_backtest(capture, data, fp_engine.load_cost_model(ROOT / "data"),
                                              first, last, aum=aum, verbose=False)
    monthly = monthly.merge(pd.DataFrame(diagnostics), on="rebalance_date", how="left", validate="one_to_one")
    return monthly, summary, pd.concat(scores, ignore_index=True) if scores else pd.DataFrame()


def period_stats(monthly, aum=1e9):
    """The brief's backtest measures plus Sharpe and predicted-vs-realized risk."""
    if monthly.empty:
        return {}
    excess = monthly.fund_net - monthly.rf
    cum = (1 + monthly.active_net).cumprod()
    ann = lambda x: float(12 * x.mean())
    te = lambda x: float(np.sqrt(12) * x.std(ddof=1))
    out = {
        "months": len(monthly),
        "first_month": str(monthly.month.min().date()), "last_month": str(monthly.month.max().date()),
        "sharpe_net": float(np.sqrt(12) * excess.mean() / excess.std(ddof=1)),
        "fund_net_pa": ann(monthly.fund_net), "benchmark_pa": ann(monthly.benchmark),
        "active_gross_pa": ann(monthly.active_gross), "cost_pa": ann(monthly.cost),
        "active_net_pa": ann(monthly.active_net), "net_active_usd_pa": ann(monthly.active_net) * aum,
        "realized_te_gross_pa": te(monthly.active_gross), "realized_te_net_pa": te(monthly.active_net),
        "information_ratio_net": ann(monthly.active_net) / te(monthly.active_net),
        "turnover_one_way_pa": ann(monthly.turnover), "avg_active_share": float(monthly.active_share.mean()),
        "avg_holdings": float(monthly.n_holdings.mean()),
        "worst_active_drawdown": float((cum / cum.cummax() - 1).min()),
        "active_t_stat": float(monthly.active_net.mean() / (monthly.active_net.std(ddof=1) / np.sqrt(len(monthly)))),
    }
    for field in ("predicted_te_annual", "risk_scale", "transfer_coefficient"):
        if field in monthly:
            out["mean_" + field] = float(pd.to_numeric(monthly[field], errors="coerce").mean())
    if "fallback" in monthly:
        out["fallback_months"] = int(monthly.fallback.eq(True).sum())
    if "paper_long_short" in monthly:
        out["paper_long_short_pa"] = ann(monthly.paper_long_short)
        out["paper_long_short_t"] = float(monthly.paper_long_short.mean()
                                          / (monthly.paper_long_short.std(ddof=1) / np.sqrt(len(monthly))))
    return out


def validate():
    data = fp_engine.load_data(ROOT / "data")
    OUT.mkdir(parents=True, exist_ok=True)
    monthly, summary, scores = _run(data, FIRST, LAST)
    paper = paper_long_short(scores, data["returns"])
    monthly = monthly.merge(paper[["rebalance_date", "paper_top", "paper_bottom", "paper_long_short"]],
                            on="rebalance_date", how="left", validate="one_to_one")
    monthly["period"] = np.where(monthly.rebalance_date <= LAST_DEV, "development", "validation")
    monthly.to_csv(OUT / "full_2001_2020_monthly.csv", index=False, float_format="%.10g")
    fresh, fresh_summary, _ = _run(data, LAST_DEV + pd.offsets.MonthEnd(1), LAST)
    fresh.to_csv(OUT / "fresh_start_2015_2020_monthly.csv", index=False, float_format="%.10g")
    record = {"engine_run_seconds": {"full_240_months": summary["run_seconds"],
                                     "fresh_72_months": fresh_summary["run_seconds"]}}
    (OUT / "validation_run.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def capacity(aum):
    import checkpoint_risk.portfolio as portfolio
    from checkpoint.source import load_inputs

    portfolio.AUM_M = aum / 1e6
    monthly, summary, _ = _run(load_inputs(ROOT / "data"), FIRST, LAST_DEV, aum=aum)
    row = {"aum_usd": aum, **period_stats(monthly, aum),
           "liquidity_repair_months": int(monthly.liquidity_repair.eq(True).sum()),
           "median_monthly_max_ownership": float(monthly.max_ownership.median()),
           "months_owning_over_5pct_of_a_company": int(monthly.holdings_over_5pct_owned.gt(0).sum())}
    folder = OUT / "capacity"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"aum_{aum:.0f}.json").write_text(json.dumps(row, indent=2) + "\n")
    return row


def seed(path=None, last_month="2020-12-31"):
    """Write the continuous run's last 36 monthly z values up to last_month as the calibration seed."""
    from checkpoint_risk.calibration import SEED_FILE, WINDOW

    full = pd.read_csv(OUT / "full_2001_2020_monthly.csv", parse_dates=["rebalance_date", "month"])
    full = full.loc[full.month <= pd.Timestamp(last_month)]
    z = full.active_gross / (full.raw_predicted_te_annual / np.sqrt(12))
    tail = pd.Series(z.to_numpy(), index=full.month.dt.strftime("%Y-%m-%d")).dropna().tail(WINDOW)
    record = {"source": "checkpoint/final/full_2001_2020_monthly.csv",
              "definition": "realized gross active return / raw predicted monthly TE at the decision",
              "ratios": {month: float(value) for month, value in tail.items()}}
    Path(path or SEED_FILE).write_text(json.dumps(record, indent=2) + "\n")
    return {"months": len(tail), "first": tail.index[0], "last": tail.index[-1],
            "scale_if_used": float(np.clip(np.sqrt(np.mean(np.square(tail))), 0.5, 2.0))}


def summarize():
    full = pd.read_csv(OUT / "full_2001_2020_monthly.csv", parse_dates=["rebalance_date", "month"])
    fresh = pd.read_csv(OUT / "fresh_start_2015_2020_monthly.csv", parse_dates=["rebalance_date", "month"])
    result = {
        "development_2001_2014": period_stats(full.loc[full.period.eq("development")]),
        "validation_2015_2020": period_stats(full.loc[full.period.eq("validation")]),
        "all_2001_2020": period_stats(full),
        "fresh_start_2015_2020": period_stats(fresh),
        "fresh_start_first_12_months": period_stats(fresh.head(12)),
        "fresh_start_after_12_months": period_stats(fresh.iloc[12:]),
    }
    rows = [json.loads(p.read_text()) for p in sorted((OUT / "capacity").glob("aum_*.json"))]
    if rows:
        table = pd.DataFrame(rows).sort_values("aum_usd")
        table.to_csv(OUT / "capacity.csv", index=False, float_format="%.10g")
        best = table.loc[table.net_active_usd_pa.idxmax()]
        result["capacity_peak"] = {"aum_usd": float(best.aum_usd), "net_active_usd_pa": float(best.net_active_usd_pa)}
        # The largest dollars from a fund that never owns more than 5% of any company.
        within = table.loc[table.months_owning_over_5pct_of_a_company.eq(0)]
        if len(within):
            best = within.loc[within.net_active_usd_pa.idxmax()]
            result["capacity_peak_within_5pct_ownership"] = {
                "rule": "largest dollars with no month owning more than 5% of any company",
                "aum_usd": float(best.aum_usd), "net_active_usd_pa": float(best.net_active_usd_pa)}
    road = []
    for label in ("development_2001_2014", "validation_2015_2020"):
        stats = result[label]
        road.append({"period": label, "paper_long_short_pa": stats["paper_long_short_pa"],
                     "long_only_gross_active_pa": stats["active_gross_pa"],
                     "net_active_pa": stats["active_net_pa"], "net_active_usd_pa_on_1bn": stats["net_active_usd_pa"]})
    pd.DataFrame(road).to_csv(OUT / "road_to_dollars.csv", index=False, float_format="%.10g")
    result["road_to_dollars"] = road
    (OUT / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=["validate", "capacity", "summarize", "seed"])
    parser.add_argument("--aum", type=float, default=1e9)
    args = parser.parse_args()
    result = {"validate": validate, "summarize": summarize, "seed": seed}.get(args.command)
    print(json.dumps(result() if result else capacity(args.aum), indent=2, default=str))


if __name__ == "__main__":
    main()
