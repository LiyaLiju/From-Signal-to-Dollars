"""Course engine entry point for the $1bn three-signal development checkpoint."""

import os
import sys
import warnings

import pandas as pd

# The engine loads this file by path, so a runner outside this folder cannot otherwise
# import the project's own modules. Put this folder first on the import path.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from checkpoint_alpha import CheckpointAlpha
from checkpoint_risk.portfolio import build_weights


_alpha = CheckpointAlpha()
_diagnostics = {}


def build_portfolio(data, date, current_weights):
    """Return current benchmark members' target weights for the following month."""
    global _diagnostics
    _diagnostics = {}
    try:
        forecast = _alpha.forecast(data, date)
        weights, _diagnostics = build_weights(data, date, current_weights, forecast)
    except Exception as exc:
        # One failed month must not end the sealed run: hold what we can and stay invested.
        warnings.warn(f"{pd.Timestamp(date).date()}: holding fallback portfolio after {exc!r}")
        weights = _fallback(data, date, current_weights)
        _diagnostics = {"fallback": True}
    return weights


def _fallback(data, date, current_weights):
    """Drifted holdings that are still members, else the benchmark."""
    bench = data["benchmark"]
    bench = bench.loc[bench.date.eq(pd.Timestamp(date))].groupby("company_id").weight.sum()
    held = current_weights.reindex(bench.index).fillna(0).clip(lower=0)
    weights = held if held.sum() > 0 else bench
    return (weights / weights.sum()).rename("weight")


def last_diagnostics():
    """Scalar diagnostics for the most recent successful decision in this module."""
    return _diagnostics.copy()
