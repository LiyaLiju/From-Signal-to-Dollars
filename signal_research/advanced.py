"""Two fixed walk-forward proposal tests. Higher scores mean preferred stocks.

Residual momentum uses monthly innovations from three PCA factors estimated from
the preceding 24 months of complete returns for prior month-end benchmark names.
Sum 12 residuals through t-1. This is a research factor model for this test.

Failure safety is minus an expanding ridge-logistic estimate of next-month
failure, fitted each December for the following holding year. Inputs are the
monthly ranks of small size, low trailing six-month return and high six-month
volatility. Train on matured labels across all listed companies. Require five
observed failures before estimating a model. No calibration or hyperparameter search.
"""

import numpy as np
import pandas as pd

LAST_DECISION = pd.Timestamp("2014-11-30")
LAST_OUTCOME = pd.Timestamp("2014-12-31")
PCA_WINDOW = 24
N_FACTORS = 3
MIN_FAILURES = 5


def _wide(frame, column, calendar, companies):
    return frame.pivot(index="date", columns="company_id", values=column).reindex(
        index=calendar, columns=companies
    )


def _pca_innovation(history, today, prior_members):
    """Standardize on past data, then remove contemporaneous common movement."""
    residual = np.full(len(today), np.nan)
    columns = np.flatnonzero(prior_members & np.isfinite(history).all(axis=0))
    if len(columns) <= N_FACTORS:
        return residual
    hist = history[:, columns]
    avg = hist.mean(axis=0)
    scale = hist.std(axis=0, ddof=1)
    varying = scale > 1e-10
    columns, avg, scale = columns[varying], avg[varying], scale[varying]
    if len(columns) <= N_FACTORS:
        return residual
    z = (history[:, columns] - avg) / scale
    eigenvalues, vectors = np.linalg.eigh(z @ z.T)
    values = eigenvalues[-N_FACTORS:]
    if values[0] <= max(1e-10, values[-1] * 1e-12):
        return residual
    # Use the smaller time-by-time Gram matrix to obtain the stock loadings.
    loadings = z.T @ vectors[:, -N_FACTORS:] / np.sqrt(values)
    observed = np.isfinite(today[columns])
    if observed.sum() <= N_FACTORS:
        return residual
    observed_z = (today[columns[observed]] - avg[observed]) / scale[observed]
    observed_loadings = loadings[observed]
    factors, _, rank, _ = np.linalg.lstsq(observed_loadings, observed_z, rcond=None)
    if rank == N_FACTORS:
        residual[columns[observed]] = (observed_z - observed_loadings @ factors) * scale[observed]
    return residual


def _residual_momentum(returns, membership):
    r = returns.to_numpy(dtype=float)
    members = membership.notna().to_numpy()
    residuals = np.full_like(r, np.nan)
    for month in range(PCA_WINDOW, len(r)):
        residuals[month] = _pca_innovation(
            r[month - PCA_WINDOW:month], r[month], members[month - 1]
        )
    observed = pd.DataFrame(residuals, index=returns.index, columns=returns.columns)
    return observed.shift(1).rolling(12, min_periods=12).sum()


def _logistic_fit(x, y):
    """Bernoulli likelihood with a unit L2 penalty on slopes and an unpenalized intercept."""
    beta = np.zeros(x.shape[1])
    beta[0] = np.log(y.sum() / (len(y) - y.sum()))
    penalty = np.eye(len(beta))
    penalty[0, 0] = 0
    for _ in range(50):
        p = 1 / (1 + np.exp(-np.clip(x @ beta, -40, 40)))
        hessian = x.T @ ((p * (1 - p))[:, None] * x) + penalty
        update = np.linalg.solve(hessian, x.T @ (y - p) - penalty @ beta)
        beta += update
        if np.max(np.abs(update)) < 1e-8:
            return beta
    raise RuntimeError("Annual failure model did not converge")


def _failure_safety(returns, caps, flags, reasons):
    # Each row is a decision. A label matures only after the following month has closed.
    live = caps.gt(0) & ~flags.eq(1)
    trailing = (1 + returns).rolling(6, min_periods=6).apply(np.prod, raw=True) - 1
    volatility = returns.rolling(6, min_periods=6).std()
    complete = live & trailing.notna() & volatility.notna()

    def rank(values):
        return 2 * values.where(complete).rank(axis=1, pct=True, method="average") - 1

    factors = [rank(-caps), rank(-trailing), rank(volatility)]
    features = np.stack([np.ones(returns.shape), *(f.to_numpy() for f in factors)], axis=2)
    ready = np.isfinite(features).all(axis=2)
    # An observed terminal acquisition is a competing outcome (zero next-month failures).
    label_known = returns.notna() & flags.isin([0, 1]) & (~flags.eq(1) | reasons.notna())
    failure = (flags.eq(1) & reasons.eq("failure")).where(label_known).shift(-1).to_numpy(dtype=float)
    safety = np.full(returns.shape, np.nan)
    months = returns.index
    holding_years = (months + pd.offsets.MonthEnd(1)).year
    for year in np.unique(holding_years):
        fit_date = pd.Timestamp(int(year) - 1, 12, 31)
        matured = (months + pd.offsets.MonthEnd(1)) <= fit_date
        train = np.asarray(matured)[:, None] & ready & np.isfinite(failure)
        y = failure[train]
        if y.sum() < MIN_FAILURES or (len(y) - y.sum()) < 1:
            continue
        beta = _logistic_fit(features[train], y)
        score = (holding_years == year)[:, None] & ready
        safety[score] = -1 / (1 + np.exp(-np.clip(features[score] @ beta, -40, 40)))
    return pd.DataFrame(safety, index=months, columns=returns.columns)


def advanced_signals(data, panel):
    """Return two Series aligned to panel rows; accepts only a development source slice."""
    names = ["residual_momentum", "failure_safety"]
    if panel.empty:
        return pd.DataFrame(index=panel.index, columns=names, dtype=float)
    end = panel["date"].max()
    if end > LAST_DECISION or panel["holding_month"].max() > LAST_OUTCOME:
        raise ValueError("Signal research accepts development decisions and outcomes only")
    sources = {}
    for name in ("market_cap", "returns", "benchmark"):
        frame = data[name]
        if frame["date"].max() > LAST_OUTCOME:
            raise ValueError(f"{name}: pass date-gated development data")
        sources[name] = frame.loc[frame["date"] <= end]
    caps = sources["market_cap"]
    calendar = pd.date_range(caps["date"].min(), end, freq=pd.offsets.MonthEnd(), name="date")
    companies = pd.Index(sorted(caps["company_id"].unique()), name="company_id")
    def wide(name, column):
        return _wide(sources[name], column, calendar, companies)

    returns = wide("returns", "ret")
    momentum = _residual_momentum(returns, wide("benchmark", "weight"))
    safety = _failure_safety(
        returns, wide("market_cap", "market_cap"), wide("returns", "delist_flag"),
        wide("returns", "delist_reason")
    )
    dates = calendar.get_indexer(panel["date"])
    ids = companies.get_indexer(panel["company_id"])
    if (dates < 0).any() or (ids < 0).any():
        raise ValueError("Panel has unknown calendar dates or company IDs")
    return pd.DataFrame({
        names[0]: momentum.to_numpy()[dates, ids],
        names[1]: safety.to_numpy()[dates, ids],
    }, index=panel.index)
