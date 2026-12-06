"""Course engine entry point for the $1bn three-signal development checkpoint."""

import warnings

import pandas as pd

from checkpoint_alpha import CheckpointAlpha
from checkpoint_risk.portfolio import build_weights, fallback_weights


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
        warnings.warn(f"{pd.Timestamp(date).date()}: using fallback portfolio after {exc!r}")
        weights, _diagnostics = fallback_weights(data, date, current_weights)
    return weights


def last_diagnostics():
    """Scalar diagnostics for the most recent successful decision in this module."""
    return _diagnostics.copy()
