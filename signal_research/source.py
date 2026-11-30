"""Read the course files with fixed limits on which numeric values may enter memory."""

from pathlib import Path

import numpy as np
import pandas as pd

from fp_engine import DATE_COLS, FILES

FIRST_HOLDING = pd.Timestamp("2001-01-31")
LAST_HOLDING = pd.Timestamp("2014-12-31")
FIRST_DECISION = pd.Timestamp("2000-12-31")
LAST_DECISION = pd.Timestamp("2014-11-30")
HOLDINGS = pd.date_range(FIRST_HOLDING, LAST_HOLDING, freq=pd.offsets.MonthEnd())
TEXT = {"company_id", "sector", "delist_reason"}


def _read_table(directory, name):
    filename, info_column = FILES[name]
    cutoff = LAST_HOLDING if name == "returns" else LAST_DECISION
    chunks = []
    for raw in pd.read_csv(Path(directory) / filename, dtype=str, na_filter=False, chunksize=25000):
        info = raw[info_column]
        if not info.str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}").all():
            raise ValueError(f"{filename}: non-ISO information date")
        # ISO dates sort chronologically. Drop all excluded values while still strings.
        kept = raw.loc[info <= cutoff.date().isoformat()].copy()
        chunks.append(kept)
    frame = pd.concat(chunks, ignore_index=True)
    for column in frame:
        if column in DATE_COLS[name]:
            frame[column] = pd.to_datetime(frame[column], format="%Y-%m-%d", errors="raise")
        elif column in TEXT:
            frame[column] = frame[column].replace("", np.nan)
        else:
            frame[column] = pd.to_numeric(frame[column].replace("", np.nan), errors="raise")
    return frame


def load_development(directory):
    """Return historical decision inputs and a separate, exact-month outcomes table."""
    data = {name: _read_table(directory, name) for name in FILES}
    returns = data["returns"]
    outcomes = returns.loc[returns.date.between(FIRST_HOLDING, LAST_HOLDING),
                           ["company_id", "date", "ret", "delist_flag"]].rename(columns={
                               "date": "holding_month", "ret": "next_return",
                               "delist_flag": "next_delist",
                           }).reset_index(drop=True)
    data["returns"] = returns.loc[returns.date <= LAST_DECISION].reset_index(drop=True)
    return data, outcomes
