"""Monthly factor risk on the rebalance-date benchmark universe."""

from dataclasses import dataclass

import numpy as np
import pandas as pd


WINDOW = 36
FACTORS = 5
MIN_MONTHS = 12


@dataclass
class FactorRisk:
    loadings: np.ndarray        # stock x factor, in monthly return units
    specific: np.ndarray        # monthly specific variance

    def tracking_error(self, active):
        exposure = self.loadings.T @ active
        return float(np.sqrt(12 * (exposure @ exposure + self.specific @ (active ** 2))))

    def scaled(self, factor):
        """The same model with every volatility multiplied by factor."""
        return FactorRisk(self.loadings * factor, self.specific * factor ** 2)

    def ideal_active(self, alpha):
        """Solve the fully invested unconstrained mean-variance problem up to scale."""
        inv_d = 1 / self.specific
        scaled = inv_d[:, None] * self.loadings
        gram = np.eye(self.loadings.shape[1]) + self.loadings.T @ scaled
        rhs = np.column_stack([alpha, np.ones_like(alpha)])
        cov_inv_rhs = inv_d[:, None] * rhs - scaled @ np.linalg.solve(gram, scaled.T @ rhs)
        signal, budget = cov_inv_rhs.T
        return signal - budget * (signal.sum() / budget.sum())


def return_history(returns, date):
    calendar = pd.date_range(end=date, periods=WINDOW, freq=pd.offsets.MonthEnd())
    recent = returns.loc[returns.date.between(calendar[0], date), ["date", "company_id", "ret"]]
    return recent.pivot(index="date", columns="company_id", values="ret").reindex(calendar)


def fit_risk(history, sectors):
    """Fit standardized PCA using a small time-by-time matrix."""
    counts = history.count()
    std = history.std()
    known = (counts >= MIN_MONTHS) & std.gt(1e-12)
    members = history.columns
    if not known.any():
        return FactorRisk(np.zeros((len(members), 0)), np.full(len(members), 0.08 ** 2))

    sample = history.loc[:, known]
    scales = std[known].clip(lower=0.02)
    standardized = ((sample - sample.mean()) / std[known]).fillna(0)
    z = (standardized / np.sqrt(counts[known] - 1)).to_numpy()
    _, vectors = np.linalg.eigh(z @ z.T)
    directions = vectors[:, -min(FACTORS, *z.shape):]
    common = np.sqrt(0.75) * scales.to_numpy()[:, None] * (z.T @ directions)
    residual = np.maximum(scales.to_numpy() ** 2 - (common ** 2).sum(axis=1),
                          0.25 * scales.to_numpy() ** 2)
    estimates = pd.DataFrame(np.column_stack([common, residual]), index=sample.columns)
    sector_medians = estimates.groupby(sectors.reindex(sample.columns)).median()
    default = sector_medians.reindex(sectors.reindex(members).to_numpy())
    default.index = members
    filled = estimates.reindex(members).fillna(default).fillna(estimates.median())
    return FactorRisk(filled.iloc[:, :-1].to_numpy(), filled.iloc[:, -1].to_numpy())
