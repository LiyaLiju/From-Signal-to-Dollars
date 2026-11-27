"""Cross-sectional metrics and calendar-month HAC inference for the locked protocol."""

import numpy as np
import pandas as pd

MIN_SCORES = 25
MIN_LEG = 5
HAC_LAGS = 6
MIN_MONTHS = 12


def align_outcomes(panel, outcomes):
    eligible = panel.loc[panel["eligible"]].copy()
    keys = ["company_id", "holding_month"]
    if not eligible["holding_month"].eq(eligible["date"] + pd.offsets.MonthEnd(1)).all():
        raise ValueError("Holding month must follow its decision by one calendar month")
    aligned = eligible.merge(outcomes, how="left", on=keys, validate="one_to_one")
    if not np.isfinite(aligned["next_return"]).all() or not aligned["next_delist"].isin([0, 1]).all():
        raise ValueError("Missing or invalid next-month outcome for an eligible member")
    return aligned


def cross_section(score, returns, delists):
    """Inputs are parallel Series for already eligible members of one decision month."""
    finite = np.isfinite(score)
    score = score.loc[finite]
    returns = returns.loc[finite]
    n = len(score)
    k = n // 5
    distinct = score.nunique()
    # Use extreme ranks of the entire tie group, so boundary ties stay together.
    low = score.rank(method="max") <= k
    high = score.rank(method="min") > n - k
    n_low, n_high = int(low.sum()), int(high.sum())
    ic = top = bottom = np.nan
    ic_status = spread_status = "ok"
    if n < MIN_SCORES:
        ic_status = spread_status = "too_few_scores"
    elif distinct < 2:
        ic_status = spread_status = "constant_score"
    else:
        if returns.nunique() < 2:
            ic_status = "constant_outcome"
        else:
            ic = score.rank(method="average").corr(returns.rank(method="average"))
        if min(n_low, n_high) < MIN_LEG:
            spread_status = "too_few_tail_names"
        else:
            top, bottom = returns.loc[high].mean(), returns.loc[low].mean()
    return {
        "eligible": len(finite), "scored": n, "coverage": n / len(finite),
        "distinct_scores": int(distinct), "eligible_delistings": int(delists.sum()),
        "scored_delistings": int(delists.loc[finite].sum()), "target_per_tail": k,
        "top_n": n_high, "bottom_n": n_low, "ic": ic, "top_return": top,
        "bottom_return": bottom, "spread": top - bottom,
        "ic_status": ic_status, "spread_status": spread_status,
    }


def hac_mean(series):
    """Calendar-indexed monthly series. Gaps contribute no estimating equation."""
    calendar = series.copy()
    calendar.index = pd.DatetimeIndex(calendar.index).to_period("M")
    if not calendar.index.is_unique:
        raise ValueError("HAC input has repeated months")
    calendar = calendar.reindex(pd.period_range(calendar.index.min(), calendar.index.max(), freq="M"))
    n = int(calendar.count())
    mean = calendar.mean()
    se = t = lower = upper = np.nan
    if n >= MIN_MONTHS:
        residuals = (calendar - mean).fillna(0).to_numpy(dtype=float)
        meat = residuals @ residuals
        for lag in range(1, HAC_LAGS + 1):
            meat += 2 * (1 - lag / (HAC_LAGS + 1)) * (residuals[lag:] @ residuals[:-lag])
        if calendar.nunique() > 1 and meat > 0 and np.isfinite(meat):
            se = np.sqrt(meat / (n * (n - 1)))
            t = mean / se
            lower, upper = mean - 1.96 * se, mean + 1.96 * se
    return {"months": n, "mean": mean, "hac_se": se, "hac_t": t,
            "ci95_low": lower, "ci95_high": upper}


def evaluate(aligned, registry):
    records = []
    for date, group in aligned.groupby("date", sort=True):
        holding = group.holding_month.iloc[0]
        for trial in registry.itertuples(index=False):
            record = cross_section(group[trial.signal] * trial.direction,
                                   group.next_return, group.next_delist)
            records.append({"trial": trial.trial, "signal": trial.signal, "decision_date": date,
                            "holding_month": holding, **record})
    return pd.DataFrame(records)


def summarize(monthly):
    rows = []
    for (trial, signal), group in monthly.groupby(["trial", "signal"], sort=False):
        group = group.set_index("holding_month").sort_index()
        usable = group.loc[group.spread.notna()]
        coverage = usable.scored.sum() / usable.eligible.sum() if len(usable) else np.nan
        row = {"trial": trial, "signal": signal, "scheduled_months": len(group),
               "eligible_observations": group.eligible.sum(), "scored_observations": group.scored.sum(),
               "coverage": group.scored.sum() / group.eligible.sum(), "coverage_on_spread_months": coverage,
               "first_spread_month": usable.index.min(), "last_spread_month": usable.index.max()}
        for metric in ["ic", "spread"]:
            stats = hac_mean(group[metric])
            row.update({f"{metric}_{key}": value for key, value in stats.items()})
        row["spread_annual_arithmetic"] = 12 * row["spread_mean"]
        row["passes_spread_t_gt_3"] = bool(row["spread_hac_t"] > 3)
        rows.append(row)
    return pd.DataFrame(rows)
