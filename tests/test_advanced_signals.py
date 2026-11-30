import unittest

import numpy as np
import pandas as pd

from signal_research.advanced import (
    _failure_safety, _pca_innovation, _residual_momentum, advanced_signals,
)


class ResearchModelTests(unittest.TestCase):
    def test_pca_removes_common_move_with_only_past_eligible_histories(self):
        rng = np.random.default_rng(197)
        factors = rng.normal(size=(24, 3))
        loadings = rng.normal(size=(3, 10))
        mean = np.linspace(-.01, .01, 10)
        history = .02 * factors @ loadings + mean
        today = .02 * np.array([1., -.6, .3]) @ loadings + mean
        history[2, -2] = np.nan
        members = np.arange(10) != 9
        innovation = _pca_innovation(history, today, members)
        np.testing.assert_allclose(innovation[:8], 0., atol=1e-11)
        self.assertTrue(np.isnan(innovation[-2:]).all())

    def test_residual_window_skips_decision_month_and_needs_full_history(self):
        rng = np.random.default_rng(321)
        dates = pd.date_range("1997-01-31", periods=39, freq=pd.offsets.MonthEnd())
        returns = pd.DataFrame(rng.normal(0., .05, (39, 12)), index=dates)
        members = pd.DataFrame(1 / 12, index=dates, columns=returns.columns)
        first = _residual_momentum(returns, members)
        self.assertTrue(first.iloc[:36].isna().all().all())
        self.assertTrue(first.iloc[36].notna().all())
        returns.iloc[36, 0] += 0.6
        changed = _residual_momentum(returns, members)
        np.testing.assert_allclose(first.iloc[36], changed.iloc[36])
        self.assertNotAlmostEqual(first.iloc[37, 0], changed.iloc[37, 0])

    def test_failure_fit_uses_only_matured_events_and_freezes_for_holding_year(self):
        rng = np.random.default_rng(42)
        dates = pd.date_range("1999-01-31", "2002-12-31", freq=pd.offsets.MonthEnd())
        r = pd.DataFrame(rng.normal(0., .05, (len(dates), 35)), index=dates)
        cap = 10000 * (1 + r).cumprod()
        flags = pd.DataFrame(0., index=dates, columns=r.columns)
        reasons = pd.DataFrame(None, index=dates, columns=r.columns, dtype=object)
        for company in range(8):
            i = 8 + company
            flags.iloc[i, company] = 1.
            reasons.iloc[i, company] = "failure"
            r.iloc[i+1:, company] = np.nan
            cap.iloc[i+1:, company] = np.nan
            flags.iloc[i+1:, company] = np.nan
        factual = _failure_safety(r, cap, flags, reasons)
        self.assertTrue(factual.loc["2000-01-31"].isna().all())
        self.assertTrue(factual.loc["2000-12-31"].dropna().between(-1, 0, inclusive="neither").all())
        self.assertGreater(factual.loc["2000-12-31"].notna().sum(), 10)
        # Relabel seven observed *future* exits. December's model cannot learn them.
        altered_flags, altered_reasons = flags.copy(), reasons.copy()
        altered_r, altered_cap = r.copy(), cap.copy()
        for company in range(10, 17):
            altered_flags.loc["2001-03-31", company] = 1.
            altered_reasons.loc["2001-03-31", company] = "failure"
            altered_r.loc["2001-04-30":, company] = np.nan
            altered_cap.loc["2001-04-30":, company] = np.nan
            altered_flags.loc["2001-04-30":, company] = np.nan
        edited = _failure_safety(altered_r, altered_cap, altered_flags, altered_reasons)
        pd.testing.assert_series_equal(factual.loc["2000-12-31"], edited.loc["2000-12-31"])
        # Change reasons alone, leaving the live universe and its ranks identical.
        acquisitions = altered_reasons.copy()
        acquisitions.loc["2001-03-31", list(range(10, 17))] = "acquired"
        other = _failure_safety(altered_r, altered_cap, altered_flags, acquisitions)
        pd.testing.assert_frame_equal(edited.loc[:"2001-11-30"], other.loc[:"2001-11-30"])
        self.assertFalse(np.isclose(edited.loc["2001-12-31", 33], other.loc["2001-12-31", 33]))

    def test_holdout_decisions_and_sources_are_rejected(self):
        panel = pd.DataFrame({"date": pd.to_datetime(["2014-12-31"]),
                              "holding_month": pd.to_datetime(["2015-01-31"])})
        with self.assertRaisesRegex(ValueError, "development"):
            advanced_signals({}, panel)
        panel["date"] = pd.Timestamp("2014-11-30")
        panel["holding_month"] = pd.Timestamp("2014-12-31")
        with self.assertRaisesRegex(ValueError, "date-gated"):
            advanced_signals({"market_cap": pd.DataFrame({"date": pd.to_datetime(["2015-01-31"])})}, panel)


if __name__ == "__main__":
    unittest.main()
