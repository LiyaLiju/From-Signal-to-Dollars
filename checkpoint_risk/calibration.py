"""Scale the risk model by how far it has recently misjudged realized active returns."""

import json
from pathlib import Path

import numpy as np
import pandas as pd


WINDOW = 36            # most recent completed holding months used
MIN_OBSERVATIONS = 12  # fewer completed months leave the model unscaled
BOUNDS = (0.5, 2.0)
DUST_WEIGHT = 1e-12    # the engine drops target weights at or below this
# The strategy's own z values for the 36 months before the sealed test (2018-2020), from the
# continuous 2001-2020 run (python -m checkpoint.final_report seed). A fresh run that starts
# after these months uses them until it has its own; it never uses a month after its decision.
SEED_FILE = Path(__file__).with_name("calibration_seed.json")


def load_seed(path=None):
    """Month -> z from a submitted file; an absent or unreadable file gives no seed."""
    try:
        ratios = json.loads(Path(SEED_FILE if path is None else path).read_text())["ratios"]
        seed = {pd.Timestamp(month): float(z) for month, z in ratios.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}
    return {month: z for month, z in seed.items() if np.isfinite(z)}


class RiskCalibration:
    """Track each decision's holdings and raw forecast, then size the next risk scale.

    For each completed holding month, z = realized gross active return of the target
    portfolio / the raw (unscaled) model's predicted monthly tracking error at its
    decision. The scale is the root mean square of the latest 36 z values, clipped to
    [0.5, 2]. A well-calibrated model gives a scale near 1. Only months completed by the
    decision date are used. Seeded z values fill months the run has not observed itself.
    """

    def __init__(self, seed=None):
        self._decisions = {}  # decision date -> [target weights, raw monthly TE, z or None]
        self._seed = load_seed() if seed is None else {pd.Timestamp(m): float(z) for m, z in seed.items()}

    def scale(self, data, date):
        date = pd.Timestamp(date)
        # A call at or before an earlier decision starts a new run from that date.
        self._decisions = {d: v for d, v in self._decisions.items() if d < date}
        observed = {month: z for month, z in self._seed.items() if month <= date}
        for decision in sorted(self._decisions):
            record = self._decisions[decision]
            if record[2] is None:
                record[2] = self._ratio(data, decision, date, *record[:2])
            if record[2] is not None:
                observed[decision + pd.offsets.MonthEnd(1)] = record[2]
        recent = [observed[month] for month in sorted(observed)][-WINDOW:]
        if len(recent) < MIN_OBSERVATIONS:
            return 1.0
        return float(np.clip(np.sqrt(np.mean(np.square(recent))), *BOUNDS))

    def record(self, date, weights, raw_predicted_te_annual):
        """Store a decision's target weights and raw annual predicted tracking error."""
        held = weights[weights > DUST_WEIGHT].copy()
        self._decisions[pd.Timestamp(date)] = [held, raw_predicted_te_annual / np.sqrt(12), None]

    @staticmethod
    def _ratio(data, decision, date, weights, raw_te_monthly):
        month = decision + pd.offsets.MonthEnd(1)
        if month > date or not np.isfinite(raw_te_monthly) or raw_te_monthly <= 0:
            return None
        try:
            returns = data["returns"]
            realized = returns.loc[returns.date.eq(month)].set_index("company_id")["ret"]
            bench = data["benchmark_returns"]
            bench_ret = bench.loc[bench.date.eq(month), "bench_ret"]
        except (KeyError, AttributeError):
            return None
        if realized.empty or len(bench_ret) != 1 or not np.isfinite(bench_ret.iloc[0]):
            return None
        # A holding without a return that month contributes nothing.
        active = float((weights * realized.reindex(weights.index)).sum()) - float(bench_ret.iloc[0])
        return active / raw_te_monthly
