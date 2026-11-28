"""Reprice the actual holdings and trades independently of the engine loop."""

import numpy as np
import pandas as pd

from .source import AUM, DECISIONS, HOLDINGS


def check_close(actual, expected, label):
    if not np.isclose(actual, expected, rtol=1e-10, atol=1e-12):
        raise ValueError(f"{label}: engine {actual!r} vs reconstruction {expected!r}")


def reconcile(monthly, positions, data, cost_model):
    """Require a complete calendar, eligible weights and matching source-derived P&L."""
    if not pd.DatetimeIndex(monthly["month"]).equals(HOLDINGS):
        raise ValueError("Engine did not return the 168 consecutive holding months")
    if not pd.DatetimeIndex(monthly["rebalance_date"]).equals(DECISIONS):
        raise ValueError("Engine rebalance dates do not match the preceding month ends")
    if not positions.index.unique(level="rebalance_date").sort_values().equals(DECISIONS):
        raise ValueError("Target holdings are missing for a scheduled rebalance")
    if positions.index.has_duplicates:
        raise ValueError("Duplicate company/decision in holdings")
    returns = data["returns"].pivot(index="date", columns="company_id", values="ret").sort_index()
    terminals = data["returns"].pivot(index="date", columns="company_id", values="delist_flag")
    benchmark = data["benchmark"].set_index(["date", "company_id"]).weight
    benchmark_return = data["benchmark_returns"].set_index("date").bench_ret
    risk_free = data["risk_free"].set_index("date").rf
    adv = data["liquidity"].set_index(["date", "company_id"]).adv_usd_m
    cap = data["market_cap"].set_index(["date", "company_id"]).market_cap

    previous = benchmark.loc[DECISIONS[0]]
    cash = 0.
    audit_rows, holding_rows = [], []
    for row in monthly.itertuples(index=False):
        t, end = row.rebalance_date, row.month
        benchmark_weights = benchmark.loc[t].sort_index()
        target = positions.loc[t].sort_index()
        if (not np.isfinite(target).all() or (target < 0).any()
                or not target.index.isin(benchmark_weights.index).all()):
            raise ValueError(f"{t.date()}: invalid or ineligible target weights")
        if not np.isclose(target.sum(), 1., atol=1e-6, rtol=0.):
            raise ValueError(f"{t.date()}: portfolio not fully invested")
        if not np.isclose(benchmark_weights.sum(), 1., atol=1e-10, rtol=0.):
            raise ValueError(f"{t.date()}: benchmark weights do not sum to one")
        weights = target.reindex(benchmark_weights.index, fill_value=0.)
        realized = returns.loc[end].reindex(weights.index)
        exits = terminals.loc[end].reindex(weights.index)
        if not np.isfinite(realized).all() or not exits.isin([0, 1]).all():
            raise ValueError(f"{end.date()}: missing member outcome")
        held = weights > 0
        if int(held.sum()) != row.n_holdings:
            raise ValueError(f"{t.date()}: holding count mismatch")
        gross = weights.dot(realized)
        bench = benchmark_weights.dot(realized)
        check_close(bench, benchmark_return.loc[end], f"{end.date()} benchmark replication")

        changes = weights.subtract(previous, fill_value=0.)
        traded = changes[changes.abs() > 1e-12].abs()
        cost = 0.
        if len(traded):
            # Rebuild volatility from a past-only calendar slice (Bessel correction).
            history = returns.loc[t - pd.offsets.MonthEnd(11):t]
            volatility = (history.std().where(history.count() >= 6) / np.sqrt(21))
            volatility = volatility.fillna(volatility.median())
            day_volume = adv.loc[t].reindex(traded.index)
            market_cap = cap.loc[t].reindex(traded.index)
            dollars = traded * AUM
            basis_points = cost_model.one_way_cost_bp(
                dollars, day_volume.fillna(day_volume.median()), volatility.reindex(traded.index),
                market_cap.fillna(market_cap.median()), t.year)
            cost = dollars.dot(basis_points) / 10_000 / AUM

        turnover = (traded.sum() + cash) / 2
        for key, expected in {
            "benchmark": bench, "rf": risk_free.loc[end], "fund_gross": gross,
            "cost": cost, "fund_net": gross - cost, "active_gross": gross - bench,
            "active_net": gross - cost - bench, "turnover": turnover,
            "active_share": (weights - benchmark_weights).abs().sum() / 2,
        }.items():
            check_close(getattr(row, key), expected, f"{end.date()} {key}")
        pnl = weights * (1 + realized)
        cash = pnl[exits == 1].sum() / pnl.sum()
        previous = pnl[held & (exits == 0)] / pnl.sum()

        audit_rows.append({
            "eligible_members": len(weights), "held_delistings": int((held & (exits == 1)).sum()),
            "benchmark_replicated": bench, "reconstructed_cost": cost,
            "cost_usd": cost * AUM,
        })
        holding_rows.append(pd.DataFrame({
            "rebalance_date": t, "month": end, "weight": weights,
            "benchmark_weight": benchmark_weights, "total_return": realized,
            "delist_flag": exits.astype(int),
        }).rename_axis("company_id").reset_index())
    audited = monthly.assign(**pd.DataFrame(audit_rows).to_dict(orient="list"))
    return audited, pd.concat(holding_rows, ignore_index=True)
