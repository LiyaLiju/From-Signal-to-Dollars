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
from checkpoint_risk.calibration import RiskCalibration
from checkpoint_risk.portfolio import build_weights, fallback_weights


_alpha = CheckpointAlpha()
# The risk model under-predicted realized tracking error in development, so each
# decision scales it by its recent forecast misses. Decisions must arrive in date order.
_calibration = RiskCalibration()
_diagnostics = {}


def build_portfolio(data, date, current_weights):
    """Return current benchmark members' target weights for the following month."""
    global _diagnostics
    _diagnostics = {}
    scale = _calibration.scale(data, date)
    try:
        forecast = _alpha.forecast(data, date)
        weights, _diagnostics = build_weights(data, date, current_weights, forecast, risk_scale=scale)
    except Exception as exc:
        warnings.warn(f"{pd.Timestamp(date).date()}: using fallback portfolio after {exc!r}")
        weights, _diagnostics = fallback_weights(data, date, current_weights, risk_scale=scale)
    _calibration.record(date, weights, _diagnostics["raw_predicted_te_annual"])
    return weights


def last_diagnostics():
    """Scalar diagnostics for the most recent successful decision in this module."""
    return _diagnostics.copy()
