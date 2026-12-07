"""Create an accounting snapshot whenever the information available to an issuer changes."""

import numpy as np
import pandas as pd

FLOWS = ["earnings", "sales", "operating_cash_flow"]
FIELDS = ["book_equity", "total_assets", *FLOWS]
# Fields that must stay positive can also be screened for values 100x too SMALL (a figure
# recorded in thousands instead of millions). Earnings, cash flow and equity can genuinely
# pass near zero, so a tiny value there is not evidence of a unit error.
POSITIVE_FIELDS = ["sales", "total_assets"]
KEY = ["company_id", "fiscal_month"]


def disclosure_snapshots(fundamentals, *, latest_only=False):
    """Publication-day snapshots, or just the latest known snapshot for each issuer."""
    reports = fundamentals.sort_values(
        ["company_id", "report_date", "fiscal_period_end"], ignore_index=True
    ).copy()
    reports["fiscal_month"] = reports["fiscal_period_end"].dt.to_period("M").astype("int64")
    if reports.duplicated(KEY).any():
        raise ValueError("fundamentals: multiple versions of the same fiscal month")
    if (reports["report_date"] < reports["fiscal_period_end"]).any():
        raise ValueError("fundamentals: report precedes fiscal period end")

    # Flag possible unit errors using only earlier disclosures in publication order.
    # Same-day releases are ordered by fiscal period, and all are usable that day.
    magnitude = reports[FIELDS].abs()
    magnitude = magnitude.where(magnitude > 0)
    invalid_sign = pd.DataFrame(False, index=reports.index, columns=FIELDS)
    invalid_sign["sales"] = reports["sales"] < 0
    invalid_sign["total_assets"] = reports["total_assets"] <= 0
    # Vectorize the original per-issuer, lagged eight-disclosure screen. The
    # optimizer calls this once per month and only needs the final snapshots.
    issuers = reports["company_id"]
    history = magnitude.mask(invalid_sign).groupby(issuers).shift()
    references = (history.groupby(issuers).rolling(8, min_periods=4).median()
                  .droplevel(0).reindex(reports.index))
    for field in FIELDS:
        value = reports[field]
        bad_sign = invalid_sign[field]
        large = value.abs() > 100 * references[field]
        small = (value.abs() < references[field] / 100) & (field in POSITIVE_FIELDS)
        reports[field + "_quality"] = np.select(
            [value.isna(), bad_sign, large, small],
            ["missing", "invalid_sign", "large_magnitude", "small_magnitude"],
            default="ok",
        )
        reports[field + "_usable"] = value.mask(bad_sign | large | small)

    # The most recently published report need not be the most recent fiscal quarter.
    reports["latest_fiscal_month"] = reports.groupby("company_id")["fiscal_month"].cummax()
    events = reports.drop_duplicates(["company_id", "report_date"], keep="last")[
        ["company_id", "report_date", "latest_fiscal_month"]
    ].rename(columns={"report_date": "disclosure_date"}).reset_index(drop=True)
    if latest_only:
        events = events.drop_duplicates("company_id", keep="last").reset_index(drop=True)
    lookup = reports.set_index(KEY)
    usable = [field + "_usable" for field in FIELDS]
    quarters = []
    known = []
    for offset in range(5):
        keys = pd.MultiIndex.from_arrays(
            [events["company_id"], events["latest_fiscal_month"] - 3 * offset], names=KEY
        )
        quarter = lookup.reindex(keys).reset_index(drop=True)
        available = quarter["report_date"].le(events["disclosure_date"])
        known.append(available)
        quarters.append(quarter[usable].where(available, axis=0))
        if offset == 0:
            current = quarter[["fiscal_period_end", "report_date", *FIELDS,
                               *(field + "_quality" for field in FIELDS)]]
    snapshot = pd.concat([events.drop(columns="latest_fiscal_month"), current], axis=1)
    snapshot["ttm_quarters_available"] = sum(flag.astype(int) for flag in known[:4])
    for field in FLOWS:
        # Ordinary addition propagates a missing quarter or a masked field.
        snapshot[field + "_ttm"] = sum(q[field + "_usable"] for q in quarters[:4])
    for field in ("book_equity", "total_assets"):
        snapshot[field + "_usable"] = quarters[0][field + "_usable"]
    snapshot["assets_year_ago"] = quarters[4]["total_assets_usable"]
    snapshot["earnings_change_yoy"] = quarters[0]["earnings_usable"] - quarters[4]["earnings_usable"]
    return snapshot
