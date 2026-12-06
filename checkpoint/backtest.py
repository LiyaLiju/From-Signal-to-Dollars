"""Run the fixed $1bn development checkpoint with the course engine."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

import fp_engine
from checkpoint_risk.portfolio import NUMERIC_TOL, TE_ANNUAL
from .audit import reconcile
from .source import AUM, DECISIONS, FIRST_DECISION, LAST_DECISION, ROOT, load_inputs


def run(output):
    from strategy import build_portfolio, last_diagnostics

    data = load_inputs(ROOT / "data")
    costs = fp_engine.load_cost_model(ROOT / "data")
    positions, forecasts = {}, []

    def capture(snapshot, date, current_weights):
        if len(positions) >= len(DECISIONS) or date != DECISIONS[len(positions)]:
            raise ValueError(f"Unexpected decision date {date}")
        for name, (_, info) in fp_engine.FILES.items():
            if (snapshot[name][info] > date).any():
                raise ValueError(f"{date.date()}: future {name} in strategy inputs")
        weights = build_portfolio(snapshot, date, current_weights)
        if weights.index.has_duplicates or not np.isfinite(weights).all():
            raise ValueError(f"{date.date()}: duplicate or nonfinite target weights")
        # The instructor engine drops weights <= 1e-12 before charging or earning.
        positions[date] = weights[weights > 1e-12].copy()
        diagnostics = last_diagnostics()
        predicted_te = diagnostics.get("predicted_te_annual", np.nan)
        if not 0 <= predicted_te <= TE_ANNUAL + NUMERIC_TOL:
            raise ValueError(f"{date.date()}: invalid predicted tracking error {predicted_te!r}")
        forecasts.append({field: diagnostics.get(field, np.nan)
                          for field in ("predicted_te_annual", "transfer_coefficient", "liquidity_repair",
                                        "member_adv_excess_weight", "max_abs_active_weight",
                                        "max_abs_sector_active", "forced_exit_weight", "fallback")})
        return weights

    monthly, summary = fp_engine.run_backtest(
        capture, data, costs, FIRST_DECISION, LAST_DECISION, aum=AUM)
    positions = pd.concat(positions, names=["rebalance_date", "company_id"])
    monthly, holdings = reconcile(monthly, positions, data, costs)
    monthly = pd.concat([monthly.reset_index(drop=True), pd.DataFrame(forecasts)], axis=1)
    # Wall-clock time varies with hardware and is not an economic result.
    del summary["run_seconds"]
    excess_returns = monthly.fund_net - monthly.rf
    excess_vol = excess_returns.std(ddof=1)
    summary.update({
        "aum_usd": AUM, "sample": "development", "first_decision": FIRST_DECISION.date().isoformat(),
        "last_decision": LAST_DECISION.date().isoformat(),
        "gross_active_usd_pa": AUM * summary["active_return_gross_pa"],
        "net_active_usd_pa": AUM * summary["active_return_net_pa"],
        "cost_usd_pa": AUM * summary["cost_pa"],
        "sharpe_ratio_net": np.sqrt(12) * excess_returns.mean() / excess_vol if excess_vol > 0 else None,
        "predicted_te_ceiling_annual": TE_ANNUAL,
        "max_predicted_te_annual": float(monthly.predicted_te_annual.max()),
        "realized_gross_te_annual": np.sqrt(12) * monthly.active_gross.std(ddof=1),
        "held_delistings": int(monthly.held_delistings.sum()),
        "member_months_audited": len(holdings),
    })
    for field in ("predicted_te_annual", "transfer_coefficient"):
        values = monthly[field].dropna()
        summary["mean_" + field] = float(values.mean()) if len(values) else None
        summary[field + "_months"] = len(values)
    summary["liquidity_repair_months"] = int(monthly.liquidity_repair.sum())
    summary["fallback_months"] = int(monthly.fallback.eq(True).sum())
    for field in ("member_adv_excess_weight", "max_abs_active_weight", "max_abs_sector_active"):
        summary["peak_" + field] = float(monthly[field].max())
    # Stage and verify all calculations before replacing prior result files.
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as folder:
        stage = Path(folder)
        monthly.to_csv(stage / "monthly.csv", index=False, float_format="%.16g")
        holdings.to_csv(stage / "holdings.csv.gz", index=False, float_format="%.16g",
                        compression={"method": "gzip", "compresslevel": 6, "mtime": 0})
        (stage / "summary.json").write_text(
            json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
        for name in ("holdings.csv.gz", "monthly.csv", "summary.json"):
            (stage / name).replace(output / name)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "checkpoint" / "results")
    print(json.dumps(run(parser.parse_args().output), indent=2))
