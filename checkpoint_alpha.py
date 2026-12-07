"""Equal-weight monthly alpha for the Group 1 checkpoint. Returns use decimals."""

import numpy as np
import pandas as pd

from checkpoint_risk.risk import fit_risk, return_history
from research_data.accounts import disclosure_snapshots


SIGNALS = ("asset_growth_yoy", "cash_flow_yield", "forward_earnings_yield")
ASSUMED_IC = 0.03


def _month(frame, date):
    return frame.loc[frame["date"].eq(date)].set_index("company_id", verify_integrity=True)


def _standardize(series):
    """Standardize finite members' percentile ranks, with ties averaged and missing scores neutral."""
    valid = series.replace([np.inf, -np.inf], np.nan).dropna()
    ranks = valid.rank(method="average", pct=True)
    scale = ranks.std(ddof=0)
    if len(ranks) < 2 or scale <= np.finfo(float).eps:
        return pd.Series(0.0, index=series.index)
    return ((ranks - ranks.mean()) / scale).reindex(series.index, fill_value=0.0)


class CheckpointAlpha:
    """Compute forecasts as of one decision from the engine's supplied tables."""

    def forecast(self, data, date):
        date = pd.Timestamp(date)
        benchmark = _month(data["benchmark"], date)
        members = benchmark.index
        caps = _month(data["market_cap"], date)["market_cap"].reindex(members)
        caps = caps.where(caps.gt(0))
        estimates = _month(data["estimates"], date).reindex(members)
        raw = pd.DataFrame(index=members, columns=SIGNALS, dtype=float)
        raw["forward_earnings_yield"] = estimates["earnings_forecast_12m"].where(
            estimates["n_analysts"].gt(0)) / caps
        accounts = data["fundamentals"]
        known = accounts.loc[accounts.report_date.le(date) & accounts.company_id.isin(members)]
        # The accounting pipeline rejects a quarter published twice (a restatement) and a report
        # dated before its quarter ends. Keep the latest published version of each quarter and
        # drop impossible dates, so one bad row cannot stop every later forecast.
        known = known.loc[~(known.report_date < known.fiscal_period_end)]
        known = (known.assign(_quarter=known.fiscal_period_end.dt.to_period("M"))
                 .sort_values(["company_id", "report_date", "fiscal_period_end"], kind="stable")
                 .drop_duplicates(["company_id", "_quarter"], keep="last")
                 .drop(columns="_quarter"))
        if not known.empty:
            current = disclosure_snapshots(known, latest_only=True).set_index("company_id")
            raw["asset_growth_yoy"] = current["total_assets_usable"] / current["assets_year_ago"] - 1
            raw["cash_flow_yield"] = current["operating_cash_flow_ttm"] / caps

        z = raw.apply(_standardize)
        score = (-z["asset_growth_yoy"] + z["cash_flow_yield"] + z["forward_earnings_yield"]) / 3
        # Calibrate the composite to one cross-sectional standard deviation. Names
        # missing all inputs have zero contributions and keep a neutral score.
        scale = score.std(ddof=0)
        if pd.notna(scale) and scale > np.finfo(float).eps:
            score = score / scale

        returns = data["returns"]
        history = returns.loc[(returns.date > date - pd.offsets.MonthEnd(24))
                              & (returns.date <= date) & returns.company_id.isin(members)]
        stats = history.groupby("company_id")["ret"].agg(["count", "std"]).reindex(members)
        volatility = stats["std"].where((stats["count"] >= 12) & stats["std"].gt(0))
        fallback = volatility.dropna().median() if volatility.notna().any() else 0.06
        volatility = volatility.fillna(fallback)

        # Size each bet by stock-specific (non-market) volatility from the optimizer's own
        # risk model, so market-sensitive stocks do not get larger bets. Rescale it to the
        # month's average total volatility, keeping the overall alpha strength unchanged.
        sectors = data["sectors"]
        sector = (sectors.loc[sectors.ipo_date <= date].set_index("company_id")["sector"]
                  .reindex(members).fillna("Unknown"))
        risk = fit_risk(return_history(returns, date).reindex(columns=members), sector)
        specific = pd.Series(np.sqrt(risk.specific), index=members)
        specific = specific * volatility.mean() / specific.mean()
        return raw.assign(score=score, volatility=volatility, specific_volatility=specific,
                          alpha=ASSUMED_IC * specific * score)
