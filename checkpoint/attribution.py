"""Attribute a saved development backtest's active return to market, size, value, momentum
and sectors.

Method, fixed before the first run on December 6, 2026:

Holdings-based attribution (exact)
    At each decision date t, for the 500 current benchmark members:
    - beta: OLS slope of the member's monthly total return on the benchmark return over the
      36 calendar months through t (at least 12 paired observations)
    - size: log market capitalization at t
    - value: book-to-market at t (latest usable published book equity / market cap)
    - momentum: compounded return from t-12 to t-1 (``momentum_12_1``)
    Each characteristic becomes a standardized percentile rank across members (ties
    averaged; missing values neutral at 0). Sectors are 0/1 indicators.

    A weighted least-squares cross-section, weights sqrt(market cap at t), regresses each
    member's total return over month t+1 (including terminal delisting returns) on the
    sector indicators and the four ranks. Its coefficients are that month's sector and style
    returns; the residual is each stock's specific return.

    With active weights a = portfolio weight - benchmark weight, the gross active return
    splits exactly into
        sum_s (a . sector_s) * sector return     -> "sectors"
        (a . X_k) * style return k               -> "beta", "size", "value", "momentum"
        a . residual                             -> "selection" (not explained by them)
    Trading cost is the difference between gross and net active return.

Returns-based check
    Monthly net active return is regressed on four long-short portfolios built from the same
    members and month-t characteristics: market (benchmark minus risk-free), small minus big
    (log cap), high minus low book-to-market, and winners minus losers (momentum_12_1). Each
    leg equally weights the top or bottom 30% of members with the characteristic observed.
    t-statistics use Newey-West standard errors with 4 lags.

All inputs are dated on or before each decision, except the month t+1 returns being
explained. Only the 2001-2014 development sample is read.

Usage: python -m checkpoint.attribution [--results checkpoint/results] [--output DIR]
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research_data import build_panel
from signal_research.source import load_development

ROOT = Path(__file__).resolve().parents[1]
STYLES = ("beta", "size", "value", "momentum")
BETA_WINDOW = 36
BETA_MIN_OBS = 12
NW_LAGS = 4
TAIL = 0.30


def rank_z(series):
    """Standardized percentile ranks; ties averaged, missing or constant inputs neutral."""
    valid = series.replace([np.inf, -np.inf], np.nan).dropna()
    ranks = valid.rank(method="average", pct=True)
    scale = ranks.std(ddof=0)
    if len(ranks) < 2 or not scale > np.finfo(float).eps:
        return pd.Series(0.0, index=series.index)
    return ((ranks - ranks.mean()) / scale).reindex(series.index, fill_value=0.0)


def trailing_beta(returns, benchmark, date, members):
    """OLS slope on the benchmark over the trailing window, NaN with too few observations."""
    calendar = pd.date_range(end=date, periods=BETA_WINDOW, freq=pd.offsets.MonthEnd())
    window = returns.reindex(index=calendar, columns=members)
    bench = benchmark.reindex(calendar).to_numpy()[:, None]
    observed = window.notna().to_numpy() & np.isfinite(bench)
    y = np.where(observed, window.to_numpy(), 0.0)
    x = np.where(observed, bench, 0.0)
    count = observed.sum(axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        x_mean = x.sum(axis=0) / count
        y_mean = y.sum(axis=0) / count
        cov = (observed * (x - x_mean) * (y - y_mean)).sum(axis=0)
        var = (observed * (x - x_mean) ** 2).sum(axis=0)
        beta = cov / var
    return pd.Series(np.where((count >= BETA_MIN_OBS) & (var > 0), beta, np.nan), index=members)


def characteristics(panel, returns, benchmark, date, members):
    """Raw month-t characteristics for the given members (missing where unavailable)."""
    rows = panel.loc[panel.date.eq(date)].set_index("company_id").reindex(members)
    cap = rows["market_cap"]
    return pd.DataFrame({
        "beta": trailing_beta(returns, benchmark, date, members),
        "size": np.log(cap.where(cap > 0)),
        "value": rows["book_to_market"],
        "momentum": rows["momentum_12_1"],
    }, index=members), cap, rows["sector"].fillna("Unknown")


def cross_section(next_return, exposures, sectors, cap):
    """WLS of next-month returns on sector indicators and styles. Returns (coefs, residual)."""
    dummies = pd.get_dummies(sectors, prefix="sector", dtype=float)
    design = pd.concat([dummies, exposures], axis=1)
    weight = np.sqrt(cap.where(cap > 0).fillna(cap[cap > 0].median()))
    root = np.sqrt(weight.to_numpy())[:, None]
    coef, *_ = np.linalg.lstsq(design.to_numpy() * root, next_return.to_numpy() * root[:, 0], rcond=None)
    coef = pd.Series(coef, index=design.columns)
    residual = next_return - design @ coef
    return coef, residual, dummies


def _tail_spread(values, next_return):
    valid = values.dropna()
    if len(valid) < 10:
        return np.nan
    low, high = valid.quantile([TAIL, 1 - TAIL])
    return float(next_return[valid.index[valid >= high]].mean() - next_return[valid.index[valid <= low]].mean())


def attribute(holdings, data, panel):
    """Monthly holdings-based attribution, returns-based factor returns, and exposures."""
    returns = data["returns"].pivot(index="date", columns="company_id", values="ret")
    benchmark = data["benchmark_returns"].set_index("date")["bench_ret"]
    rows, exposure_rows = [], []
    for date, book in holdings.groupby("rebalance_date", sort=True):
        book = book.set_index("company_id")
        members = book.index
        active = book["weight"] - book["benchmark_weight"]
        next_return = book["total_return"]
        raw, cap, sectors = characteristics(panel, returns, benchmark, date, members)
        exposures = raw.apply(rank_z)
        coef, residual, dummies = cross_section(next_return, exposures, sectors, cap)
        row = {"rebalance_date": date, "month": book["month"].iloc[0],
               "active_gross": float(active @ next_return)}
        sector_cols = [c for c in coef.index if c.startswith("sector_")]
        row["sectors"] = float((active @ dummies[sector_cols]) @ coef[sector_cols])
        for style in STYLES:
            row[style] = float(active @ exposures[style]) * float(coef[style])
        row["selection"] = float(active @ residual)
        explained = row["sectors"] + sum(row[s] for s in STYLES) + row["selection"]
        if not np.isclose(explained, row["active_gross"], rtol=0, atol=1e-12):
            raise ValueError(f"{date.date()}: attribution does not add up to the active return")
        # Returns-based factor portfolios from the same members and characteristics.
        row["f_smb"] = -_tail_spread(raw["size"], next_return)
        row["f_hml"] = _tail_spread(raw["value"], next_return)
        row["f_mom"] = _tail_spread(raw["momentum"], next_return)
        rows.append(row)
        exposure_rows.append({"rebalance_date": date, **{f"exposure_{s}": float(active @ exposures[s]) for s in STYLES},
                              "abs_sector_active": float(np.abs(active @ dummies).sum() / 2),
                              **{f"style_return_{s}": float(coef[s]) for s in STYLES}})
    return pd.DataFrame(rows), pd.DataFrame(exposure_rows)


def newey_west(y, x=None, lags=NW_LAGS):
    """OLS with an intercept; returns coefficients, Newey-West t-statistics and R^2."""
    y = np.asarray(y, dtype=float)
    columns = [np.ones(len(y))]
    if x is not None:
        columns.append(np.asarray(x, dtype=float).reshape(len(y), -1))
    design = np.column_stack(columns)
    coef, *_ = np.linalg.lstsq(design, y, rcond=None)
    resid = y - design @ coef
    scores = design * resid[:, None]
    meat = scores.T @ scores
    for lag in range(1, lags + 1):
        weight = 1 - lag / (lags + 1)
        gamma = scores[lag:].T @ scores[:-lag]
        meat += weight * (gamma + gamma.T)
    bread = np.linalg.inv(design.T @ design)
    se = np.sqrt(np.diag(bread @ meat @ bread))
    r2 = 1 - resid.var() / y.var() if y.var() > 0 else np.nan
    return coef, coef / se, r2


def summarize(attribution, exposures, monthly):
    parts = ["sectors", *STYLES, "selection"]
    frame = attribution.merge(monthly[["month", "active_net", "cost", "benchmark", "rf"]], on="month",
                              validate="one_to_one")
    total_var = frame.active_gross.var(ddof=1)
    contributions = {}
    for part in [*parts, "cost"]:
        series = -frame["cost"] if part == "cost" else frame[part]
        _, t, _ = newey_west(series)
        contributions[part] = {
            "annual": float(12 * series.mean()), "t_stat": float(t[0]),
            "share_of_active_variance": (float(np.cov(series, frame.active_gross)[0, 1] / total_var)
                                         if part != "cost" else None),
        }
    avg_exposure = {s: float(exposures[f"exposure_{s}"].mean()) for s in STYLES}
    avg_exposure["abs_sector_active"] = float(exposures.abs_sector_active.mean())
    factors = pd.DataFrame({"mkt": frame.benchmark - frame.rf, "smb": frame.f_smb,
                            "hml": frame.f_hml, "mom": frame.f_mom})
    ok = factors.notna().all(axis=1)
    coef, t, r2 = newey_west(frame.active_net[ok], factors[ok])
    regression = {"months": int(ok.sum()), "alpha_annual": float(12 * coef[0]), "alpha_t": float(t[0]), "r2": float(r2),
                  **{f"{name}_loading": float(c) for name, c in zip(factors, coef[1:])},
                  **{f"{name}_t": float(v) for name, v in zip(factors, t[1:])}}
    return {
        "months": len(frame),
        "active_gross_annual": float(12 * frame.active_gross.mean()),
        "active_net_annual": float(12 * frame.active_net.mean()),
        "contributions": contributions,
        "average_active_exposure": avg_exposure,
        "factor_regression_net_active": regression,
    }


def run(results, output):
    holdings = pd.read_csv(Path(results) / "holdings.csv.gz", parse_dates=["rebalance_date", "month"])
    monthly = pd.read_csv(Path(results) / "monthly.csv", parse_dates=["rebalance_date", "month"])
    data, _ = load_development(ROOT / "data")
    panel = build_panel(data)
    attribution, exposures = attribute(holdings, data, panel)
    summary = summarize(attribution, exposures, monthly)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    attribution.merge(exposures, on="rebalance_date").to_csv(output / "attribution_monthly.csv", index=False,
                                                             float_format="%.10g")
    (output / "attribution_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", default=ROOT / "checkpoint" / "results")
    parser.add_argument("--output", default=ROOT / "checkpoint" / "results" / "attribution")
    args = parser.parse_args()
    print(json.dumps(run(args.results, args.output), indent=2))


if __name__ == "__main__":
    main()
