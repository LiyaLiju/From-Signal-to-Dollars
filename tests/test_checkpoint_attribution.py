import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from checkpoint.attribution import STYLES, attribute, cross_section, newey_west, rank_z, trailing_beta
from research_data import build_panel
from signal_research.source import load_development

ROOT = Path(__file__).resolve().parents[1]


class PieceTests(unittest.TestCase):
    def test_rank_z_is_neutral_for_missing_and_constant_inputs(self):
        z = rank_z(pd.Series([3., np.nan, 1., 2., np.inf]))
        np.testing.assert_allclose(z[[1, 4]], 0.)
        self.assertTrue(z[2] < z[3] < z[0])
        np.testing.assert_allclose(rank_z(pd.Series([5., 5., np.nan])), 0.)

    def test_trailing_beta_needs_twelve_paired_months(self):
        months = pd.date_range(end="2005-12-31", periods=36, freq=pd.offsets.MonthEnd())
        rng = np.random.default_rng(3)
        bench = pd.Series(rng.normal(.01, .04, 36), index=months)
        returns = pd.DataFrame({"A": 1.5 * bench + rng.normal(0, 1e-4, 36), "B": bench})
        returns.loc[months[:25], "B"] = np.nan  # only 11 observations left
        beta = trailing_beta(returns, bench, months[-1], pd.Index(["A", "B", "C"]))
        self.assertAlmostEqual(beta["A"], 1.5, places=2)
        self.assertTrue(beta[["B", "C"]].isna().all())

    def test_cross_section_recovers_planted_sector_and_style_returns(self):
        rng = np.random.default_rng(8)
        ids = pd.Index([f"S{i}" for i in range(60)])
        sectors = pd.Series([f"X{i % 3}" for i in range(60)], index=ids)
        exposures = pd.DataFrame(rng.normal(size=(60, 4)), index=ids, columns=list(STYLES))
        sector_ret = {"X0": .01, "X1": -.02, "X2": .005}
        style_ret = np.array([.003, -.004, .002, .001])
        next_return = sectors.map(sector_ret) + exposures @ style_ret
        cap = pd.Series(rng.uniform(100, 10_000, 60), index=ids)
        coef, residual, _ = cross_section(next_return, exposures, sectors, cap)
        np.testing.assert_allclose(coef[list(STYLES)], style_ret, atol=1e-12)
        np.testing.assert_allclose(coef[["sector_X0", "sector_X1", "sector_X2"]], [.01, -.02, .005], atol=1e-12)
        np.testing.assert_allclose(residual, 0., atol=1e-12)

    def test_newey_west_coefficients_match_least_squares(self):
        rng = np.random.default_rng(5)
        x = rng.normal(size=(120, 2))
        y = .002 + x @ [.5, -.3] + rng.normal(0, .01, 120)
        coef, t, r2 = newey_west(y, x)
        expected, *_ = np.linalg.lstsq(np.column_stack([np.ones(120), x]), y, rcond=None)
        np.testing.assert_allclose(coef, expected)
        self.assertGreater(abs(t[1]), 10)
        self.assertGreater(r2, .9)


class SavedResultTests(unittest.TestCase):
    def test_saved_backtest_splits_exactly_into_parts(self):
        holdings = pd.read_csv(ROOT / "checkpoint/results/holdings.csv.gz", parse_dates=["rebalance_date", "month"])
        monthly = pd.read_csv(ROOT / "checkpoint/results/monthly.csv", parse_dates=["month"])
        first = sorted(holdings.rebalance_date.unique())[:3]
        data, _ = load_development(ROOT / "data")
        result, exposures = attribute(holdings.loc[holdings.rebalance_date.isin(first)], data, build_panel(data))
        parts = result[["sectors", *STYLES, "selection"]].sum(axis=1)
        expected = monthly.set_index("month").active_gross.reindex(result.month)
        np.testing.assert_allclose(parts, expected, atol=1e-12)
        self.assertEqual(len(exposures), 3)
        self.assertTrue(result[["f_smb", "f_hml", "f_mom"]].notna().all().all())


if __name__ == "__main__":
    unittest.main()
