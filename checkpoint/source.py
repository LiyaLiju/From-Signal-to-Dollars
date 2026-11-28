"""Inputs allowed for the fixed, 168-month development backtest."""

from pathlib import Path

import pandas as pd

from fp_engine import FILES
from signal_research.source import FIRST_DECISION, HOLDINGS, LAST_DECISION, LAST_HOLDING, _read_table

AUM = 1_000_000_000
DECISIONS = HOLDINGS - pd.offsets.MonthEnd()
ROOT = Path(__file__).resolve().parents[1]


def load_inputs(directory):
    """Use the research cutoffs, extending only the two market outcome series."""
    data = {}
    for name, (filename, information_date) in FILES.items():
        if name in ("benchmark_returns", "risk_free"):
            # Frozen research needs only decision history for these two small files.
            # The engine also needs their final realized month. Gate before casting.
            raw = pd.read_csv(Path(directory) / filename, dtype=str, na_filter=False)
            dates = raw[information_date]
            if not dates.str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}").all():
                raise ValueError(f"{filename}: non-ISO information date")
            frame = raw.loc[dates <= LAST_HOLDING.date().isoformat()].copy()
            frame[information_date] = pd.to_datetime(frame[information_date], format="%Y-%m-%d")
            value = {"benchmark_returns": "bench_ret", "risk_free": "rf"}[name]
            frame[value] = pd.to_numeric(frame[value], errors="raise")
        else:
            # Already admits the December 2014 terminal company returns for scoring.
            frame = _read_table(directory, name)
        data[name] = frame
    return data
