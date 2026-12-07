"""One-time 2015-2020 validation of the three signals that passed the development screen.

Uses the registered protocol unchanged (PROTOCOL.md, metrics.py): monthly Spearman IC,
equal-weight top-minus-bottom quintile spread with whole tie groups, and six-lag HAC
t-statistics. The same code also re-scores 2001-2014 with today's pipeline, so the two periods
are measured identically. (Unlike the original research run, that pipeline now includes the
accounting screen for values recorded 1000x too small.)

Usage: python -m signal_research.validation   ->  signal_research/results/validation/
"""

from pathlib import Path

import pandas as pd

from fp_engine import load_data
from research_data import build_panel
from .__main__ import load_registry
from .metrics import align_outcomes, evaluate, summarize
from .source import load_development

PACKAGE = Path(__file__).resolve().parent
SELECTED = ("asset_growth_yoy", "cash_flow_yield", "forward_earnings_yield")
VALIDATION = pd.date_range("2015-01-31", "2020-12-31", freq=pd.offsets.MonthEnd())


def _outcomes(returns, months):
    rows = returns.loc[returns.date.isin(months), ["company_id", "date", "ret", "delist_flag"]]
    return rows.rename(columns={"date": "holding_month", "ret": "next_return",
                                "delist_flag": "next_delist"}).reset_index(drop=True)


def run(data_directory=PACKAGE.parent / "data", output_directory=PACKAGE / "results" / "validation"):
    registry = load_registry()
    registry = registry.loc[registry.signal.isin(SELECTED)].reset_index(drop=True)

    development, outcomes = load_development(data_directory)
    dev_panel = build_panel(development, split="development")
    dev = evaluate(align_outcomes(dev_panel, outcomes), registry).assign(period="development")

    data = load_data(data_directory)
    val_panel = build_panel(data, split="validation")
    aligned = align_outcomes(val_panel, _outcomes(data["returns"], VALIDATION))
    if not pd.DatetimeIndex(aligned.holding_month.unique()).sort_values().equals(VALIDATION):
        raise ValueError("Expected every validation holding month from Jan 2015 to Dec 2020")
    val = evaluate(aligned, registry).assign(period="validation")

    summary = pd.concat([summarize(dev).assign(period="development_2001_2014"),
                         summarize(val).assign(period="validation_2015_2020")], ignore_index=True)
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    pd.concat([dev, val], ignore_index=True).to_csv(output_directory / "monthly.csv", index=False,
                                                     date_format="%Y-%m-%d", float_format="%.15g")
    summary.to_csv(output_directory / "summary.csv", index=False, date_format="%Y-%m-%d", float_format="%.15g")
    return summary


def main():
    summary = run()
    columns = ["period", "signal", "ic_mean", "ic_hac_t", "spread_mean", "spread_hac_t",
               "spread_annual_arithmetic", "passes_spread_t_gt_3", "coverage"]
    print(summary[columns].to_string(index=False, float_format=lambda v: f"{v:.4f}"))


if __name__ == "__main__":
    main()
