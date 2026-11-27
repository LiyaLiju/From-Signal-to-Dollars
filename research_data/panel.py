"""Point-in-time company-month research inputs for the course data and engine."""

import numpy as np
import pandas as pd
from pandas.tseries.offsets import MonthEnd

from fp_engine import DATE_COLS, cut_data, load_data
from .accounts import FIELDS, disclosure_snapshots

KEY = ["company_id", "date"]
VALUES = {
    "market_cap": ["market_cap"], "returns": ["ret", "delist_flag", "delist_reason"],
    "benchmark": ["weight"], "benchmark_returns": ["bench_ret"], "risk_free": ["rf"],
    "sectors": ["sector"], "estimates": ["earnings_forecast_12m", "n_analysts"],
    "liquidity": ["adv_usd_m"], "alt_data": ["web_traffic_index"], "fundamentals": FIELDS,
}
MONTHLY_COMPANY = ["returns", "benchmark", "estimates", "liquidity", "alt_data"]
FEATURES = (
    "forecast_revision_1m", "forward_earnings_yield", "analyst_change_1m",
    "traffic_growth_yoy", "seasonal_earnings_change_to_cap", "book_to_market",
    "cash_flow_yield", "accruals_to_assets", "asset_growth_yoy", "momentum_12_1",
    "reversal_1m", "volatility_12m",
)
# Windows refer to the month whose return would follow the decision.
SPLITS = {
    "warmup": (None, "2000-12-31"),
    "development": ("2001-01-31", "2014-12-31"),
    "validation": ("2015-01-31", "2020-12-31"),
    "all": (None, None),
}


def _check_tables(data):
    cap_keys = pd.MultiIndex.from_frame(data["market_cap"][KEY])
    for name, values in VALUES.items():
        frame = data[name]
        dates = DATE_COLS[name]
        company = name not in ("benchmark_returns", "risk_free")
        identity = (["company_id"] if company else []) + (
            [] if name == "sectors" else [dates[0]]
        )
        required = set(values + dates + identity)
        if not required.issubset(frame.columns):
            raise ValueError(f"{name}: missing columns {sorted(required.difference(frame.columns))}")
        if frame[list(set(identity + dates))].isna().any().any() or frame.duplicated(identity).any():
            raise ValueError(f"{name}: missing date/identifier or duplicate key {identity}")
        if "date" in dates and not frame["date"].dt.is_month_end.all():
            raise ValueError(f"{name}: expected calendar month-end dates")
        numeric = frame[values].select_dtypes(include=np.number)
        if np.isinf(numeric.to_numpy()).any():
            raise ValueError(f"{name}: infinite numeric input")
        if name in MONTHLY_COMPANY and not pd.MultiIndex.from_frame(frame[KEY]).isin(cap_keys).all():
            raise ValueError(f"{name}: company-month without a market-cap observation")

    weights = data["benchmark"]["weight"]
    if weights.isna().any() or (weights < 0).any():
        raise ValueError("benchmark: invalid weights")
    totals = data["benchmark"].groupby("date")["weight"].sum().reindex(data["market_cap"]["date"].unique())
    if not np.allclose(totals, 1, rtol=0, atol=1e-8):
        raise ValueError("benchmark: missing month or weights do not sum to one")
    cap = data["market_cap"]["market_cap"]
    if cap.isna().any() or (cap <= 0).any():
        raise ValueError("market_cap: missing or nonpositive capitalization")
    ret = data["returns"]
    if (ret["ret"] < -1).any() or not ret["delist_flag"].isin([0, 1]).all():
        raise ValueError("returns: invalid total return or delisting flag")
    end = ret.loc[ret["delist_flag"].eq(1)].set_index("company_id")["date"]
    if not end.index.is_unique or (data["market_cap"]["date"] > data["market_cap"]["company_id"].map(end)).any():
        raise ValueError("returns: repeated delisting or company-month after final delisting")


def _monthly_features(panel):
    # Explicit calendar keys prevent row shifts from bridging gaps or issuer boundaries.
    month = panel["date"].dt.to_period("M").astype("int64")
    source = panel.set_index([panel["company_id"], month])

    def lag(field, months):
        keys = pd.MultiIndex.from_arrays([panel["company_id"], month - months])
        return pd.Series(source[field].reindex(keys).to_numpy(), index=panel.index)

    cap = panel["market_cap"]
    panel["return_available"] = panel["ret"].notna()
    panel["forecast_available"] = panel["n_analysts"].gt(0) & panel["earnings_forecast_12m"].notna()
    panel["forecast_coverage_conflict"] = (
        panel["n_analysts"].gt(0) != panel["earnings_forecast_12m"].notna()
    ) | panel["n_analysts"].lt(0)
    forecast = panel["earnings_forecast_12m"].where(panel["forecast_available"])
    old_forecast = lag("earnings_forecast_12m", 1).where(lag("n_analysts", 1) > 0)
    panel["forecast_revision_1m"] = (forecast - old_forecast) / lag("market_cap", 1)
    panel["forward_earnings_yield"] = forecast / cap
    counts = panel["n_analysts"]
    last_counts = lag("n_analysts", 1)
    panel["analyst_change_1m"] = (counts - last_counts).where((counts >= 0) & (last_counts >= 0))
    traffic = panel["web_traffic_index"]
    panel["traffic_available"] = traffic.gt(0)
    prior = lag("web_traffic_index", 12)
    panel["traffic_growth_yoy"] = (traffic / prior.where(prior > 0) - 1).where(traffic > 0)

    panel["seasonal_earnings_change_to_cap"] = panel["earnings_change_yoy"] / cap
    panel["book_to_market"] = panel["book_equity_usable"] / cap
    panel["cash_flow_yield"] = panel["operating_cash_flow_ttm"] / cap
    assets, old_assets = panel["total_assets_usable"], panel["assets_year_ago"]
    panel["accruals_to_assets"] = (panel["earnings_ttm"] - panel["operating_cash_flow_ttm"]) / (
        (assets + old_assets) / 2
    )
    panel["asset_growth_yoy"] = assets / old_assets - 1

    group = panel["company_id"]
    complete_span = (month - month.groupby(group).shift(11)).eq(11)
    returns = panel["ret"].groupby(group).rolling(12, min_periods=12)
    vol = returns.std().droplevel(0).reindex(panel.index)
    panel["volatility_12m"] = (np.sqrt(12) * vol).where(complete_span)
    gross = (1 + panel["ret"]).groupby(group).rolling(12, min_periods=12)
    cumulative = gross.apply(np.prod, raw=True).droplevel(0).reindex(panel.index) - 1
    prior_window = cumulative.where(complete_span).groupby(group).shift(1)
    panel["momentum_12_1"] = prior_window.where(month.groupby(group).diff().eq(1))
    panel["reversal_1m"] = -panel["ret"]


def build_panel(data, *, split="development", through=None):
    """Build inputs from fp_engine DataFrames. 'through' is the last decision date."""
    if split not in SPLITS:
        raise ValueError(f"split must be one of {list(SPLITS)}")
    first_holding, last_holding = SPLITS[split]
    last_date = data["market_cap"]["date"].max()
    if pd.isna(last_date):
        raise ValueError("market_cap: no observations")
    if through is not None:
        last_date = min(last_date, pd.Timestamp(through))
    if last_holding:
        last_date = min(last_date, pd.Timestamp(last_holding) - MonthEnd(1))
    # The supplied engine filters accounts on report_date and the roster on ipo_date.
    data = cut_data(data, last_date)
    _check_tables(data)
    panel = data["market_cap"].copy()
    if panel.empty:
        raise ValueError("No market-cap observations on or before cutoff")
    for name in MONTHLY_COMPANY:
        panel = panel.merge(data[name], on=KEY, how="left", validate="one_to_one")
    panel = panel.merge(data["sectors"], on="company_id", how="left", validate="many_to_one")
    if panel["ipo_date"].isna().any() or (panel["date"] < panel["ipo_date"]).any():
        raise ValueError("sectors: missing listing information or observation before IPO")
    panel["benchmark_member"] = panel["weight"].notna()
    panel["eligible"] = panel["benchmark_member"] & ~panel["delist_flag"].eq(1)
    for name in ["benchmark_returns", "risk_free"]:
        panel = panel.merge(data[name], on="date", how="left", validate="many_to_one")

    reports = disclosure_snapshots(data["fundamentals"])
    panel = pd.merge_asof(
        panel.sort_values("date"), reports.sort_values("disclosure_date"),
        left_on="date", right_on="disclosure_date", by="company_id", direction="backward",
    ).sort_values(KEY, ignore_index=True)
    panel["report_age_days"] = (panel["date"] - panel["report_date"]).dt.days
    panel["holding_month"] = panel["date"] + MonthEnd(1)
    panel["split"] = np.select(
        [panel["holding_month"] < "2001-01-01", panel["holding_month"] < "2015-01-01",
         panel["holding_month"] < "2021-01-01"],
        ["warmup", "development", "validation"], default="after_validation",
    )
    _monthly_features(panel)
    if first_holding:
        panel = panel.loc[panel["holding_month"] >= first_holding]
    return panel.sort_values(["date", "company_id"], ignore_index=True)


def load_panel(data_dir="data", *, split="development", through=None):
    """Read the ten course CSVs with the engine loader and prepare a research panel."""
    return build_panel(load_data(data_dir), split=split, through=through)
