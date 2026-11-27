"""Run the 14 registered trials using only the prescribed development dates."""

import argparse
import json
import platform
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from fp_engine import FILES
from research_data import FEATURES, build_panel
from .metrics import align_outcomes, evaluate, summarize
from .report import render
from .source import HOLDINGS, LAST_DECISION, load_development

PACKAGE = Path(__file__).resolve().parent
ADVANCED = ("residual_momentum", "failure_safety")


def load_registry():
    registry = pd.read_csv(PACKAGE / "trials.csv")
    if (tuple(registry.signal) != (*FEATURES, *ADVANCED)
            or registry.trial.nunique() != len(registry)
            or not registry.direction.isin([-1, 1]).all()):
        raise ValueError("Trial register must specify all fourteen candidates exactly once")
    return registry


def run(data_directory, output_directory):
    from .advanced import advanced_signals

    registry = load_registry()
    data, outcomes = load_development(data_directory)
    panel = build_panel(data, split="development", through=LAST_DECISION)
    dates = pd.DatetimeIndex(panel.holding_month.unique()).sort_values()
    if not dates.equals(HOLDINGS):
        raise ValueError("Expected every development holding month from Jan 2001 to Dec 2014")
    advanced = advanced_signals(data, panel)
    if tuple(advanced.columns) != ADVANCED or not advanced.index.equals(panel.index):
        raise ValueError("Advanced signals must match the input panel index and candidate names")
    aligned = align_outcomes(panel.join(advanced), outcomes)
    if not pd.DatetimeIndex(aligned.holding_month.unique()).sort_values().equals(HOLDINGS):
        raise ValueError("Expected eligible benchmark members in each development month")
    monthly = evaluate(aligned, registry)
    summary = summarize(monthly)

    # Stage complete outputs before replacing individual files on a successful run.
    output_directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_directory) as temp:
        stage = Path(temp)
        for frame, name in [(monthly, "monthly.csv"), (summary, "summary.csv")]:
            frame.to_csv(stage / name, index=False, date_format="%Y-%m-%d",
                         float_format="%.15g", lineterminator="\n")
        (stage / "REPORT.md").write_text(render(summary, monthly), encoding="utf-8")
        metadata = {
            "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "holding_start": str(HOLDINGS[0].date()), "holding_end": str(HOLDINGS[-1].date()),
            "decisions": len(HOLDINGS), "eligible_company_months": len(aligned),
            "all_issuer_panel_rows": len(panel), "registered_trials": len(registry),
            "source_tables": {
                name: {"rows_for_signals": len(table), "info_date": FILES[name][1],
                       "first": str(table[FILES[name][1]].min().date()),
                       "last": str(table[FILES[name][1]].max().date())} for name, table in data.items()
            },
            "outcome_rows_before_membership_filter": len(outcomes),
            "sha256": {name: sha256(path.read_bytes()).hexdigest() for name, path in [
                ("protocol", PACKAGE / "PROTOCOL.md"), ("trial_register", PACKAGE / "trials.csv"),
                ("advanced_implementation", PACKAGE / "advanced.py"), ("monthly", stage / "monthly.csv"),
                ("summary", stage / "summary.csv")]},
        }
        (stage / "run.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        for name in ["monthly.csv", "summary.csv", "REPORT.md", "run.json"]:
            (stage / name).replace(output_directory / name)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=PACKAGE.parent / "data")
    parser.add_argument("--output", type=Path, default=PACKAGE / "results")
    args = parser.parse_args()
    summary = run(args.data, args.output)
    print(f"{len(summary)} trials, {int(summary.passes_spread_t_gt_3.sum())} pass spread t > 3. "
          f"Report: {args.output / 'REPORT.md'}")


if __name__ == "__main__":
    main()
