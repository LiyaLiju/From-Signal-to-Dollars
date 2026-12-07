import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from checkpoint_alpha import ASSUMED_IC, CheckpointAlpha, SIGNALS, _standardize
from research_data import build_panel
from signal_research.source import load_development


class CheckpointAlphaTests(unittest.TestCase):
    def test_standardized_ranks_average_ties_and_preserve_order(self):
        x = pd.Series([np.nan, 9., 2., 1., np.inf, 3., 2.], index=list("abcdefg"))
        z = _standardize(x)
        ranks = np.array([1., .5, .2, .8, .5])  # Both 2s split the second and third ranks.
        np.testing.assert_allclose(z.loc[list("bcdfg")], (ranks - ranks.mean()) / ranks.std())
        np.testing.assert_array_equal(z.loc[["a", "e"]], 0.)
        pd.testing.assert_index_equal(z.index, x.index)
        x["b"] = 1e12
        pd.testing.assert_series_equal(_standardize(x), z)

    def test_missing_singleton_and_constant_samples_are_neutral(self):
        for observations in ([np.nan, -np.inf], [3., np.nan], [3., 3., np.nan]):
            with self.subTest(observations=observations):
                np.testing.assert_allclose(_standardize(pd.Series(observations)), 0.)

    def test_asof_forecast_matches_registered_features_and_physical_cutoff(self):
        # Rebuild the base research features for an early decision. Future rows are
        # supplied to forecast in one run and physically absent in the other.
        from fp_engine import cut_data
        date = pd.Timestamp("2001-12-31")
        data, _ = load_development(Path(__file__).resolve().parents[1] / "data")
        early = cut_data(data, date)
        panel = build_panel(early)
        expected = panel.loc[(panel.date == date) & panel.eligible].set_index("company_id")
        model = CheckpointAlpha()
        current = model.forecast(early, date).sort_index()
        pd.testing.assert_frame_equal(current, model.forecast(data, date).sort_index())
        pd.testing.assert_frame_equal(current[list(SIGNALS)], expected[list(SIGNALS)].sort_index())
        self.assertEqual(len(current), 500)
        self.assertAlmostEqual(current.score.std(ddof=0), 1.0)
        self.assertAlmostEqual(current.score.mean(), 0.0)
        self.assertTrue(np.isfinite(current.alpha).all())
        np.testing.assert_allclose(current.alpha, ASSUMED_IC * current.specific_volatility * current.score)
        # Bets are sized by the optimizer's own specific risk, rescaled to the month's
        # average total volatility.
        from checkpoint_risk.risk import fit_risk, return_history
        sector = early["sectors"].set_index("company_id")["sector"].reindex(current.index).fillna("Unknown")
        risk = fit_risk(return_history(early["returns"], date).reindex(columns=current.index), sector)
        specific = np.sqrt(risk.specific)
        np.testing.assert_allclose(current.specific_volatility,
                                   specific * current.volatility.mean() / specific.mean())
        self.assertAlmostEqual(current.specific_volatility.mean(), current.volatility.mean())
        self.assertTrue((current.specific_volatility < current.volatility * 10).all())
        for signal in SIGNALS:
            self.assertGreater(current[signal].notna().sum(), 100)
        signed = (-_standardize(current.asset_growth_yoy) + _standardize(current.cash_flow_yield)
                  + _standardize(current.forward_earnings_yield)) / 3
        np.testing.assert_allclose(current.score, signed / signed.std(ddof=0))
        # An issuer with all three inputs removed retains neutral alpha.
        name = current.index[0]
        early["fundamentals"] = early["fundamentals"].loc[early["fundamentals"].company_id != name]
        early["estimates"] = early["estimates"].loc[early["estimates"].company_id != name]
        self.assertEqual(model.forecast(early, date).at[name, "alpha"], 0.)


class BadAccountsTests(unittest.TestCase):
    def test_restated_and_misdated_reports_do_not_stop_the_forecast(self):
        from fp_engine import cut_data
        date = pd.Timestamp("2001-12-31")
        data, _ = load_development(Path(__file__).resolve().parents[1] / "data")
        clean = cut_data(data, date)
        expected = CheckpointAlpha().forecast(clean, date)
        accounts = clean["fundamentals"]
        member = expected.index[0]
        latest = accounts.loc[accounts.company_id.eq(member)].sort_values("report_date").iloc[[-1]]
        restated = latest.assign(report_date=latest.report_date + pd.Timedelta(days=1))
        misdated = latest.assign(fiscal_period_end=date + pd.offsets.MonthEnd(3),
                                 report_date=date - pd.Timedelta(days=1))
        broken = dict(clean, fundamentals=pd.concat([accounts, restated, misdated], ignore_index=True))
        self.assertTrue((restated.report_date <= date).all() and (misdated.report_date <= date).all())
        pd.testing.assert_frame_equal(CheckpointAlpha().forecast(broken, date), expected)


if __name__ == "__main__":
    unittest.main()
