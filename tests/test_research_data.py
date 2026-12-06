from pathlib import Path
import unittest

import numpy as np
import pandas as pd

from fp_engine import cut_data, load_data
from research_data import FEATURES, build_panel
from research_data.accounts import disclosure_snapshots


def monthly_fixture():
    dates = pd.date_range("2013-09-30", "2016-03-31", freq=pd.offsets.MonthEnd())
    index = pd.MultiIndex.from_product([["A", "B"], dates], names=["company_id", "date"])
    keys = index.to_frame(index=False)
    # A has an IPO row with no return. B holds the entire benchmark throughout.
    returns = keys[~(keys.company_id.eq("A") & keys.date.eq(dates[0]))].copy()
    returns["ret"] = np.where(returns.company_id.eq("A"), 0.01, -0.02)
    returns["delist_flag"] = (returns.company_id.eq("A") & returns.date.eq(dates[-1])).astype(int)
    returns["delist_reason"] = np.where(returns.delist_flag.eq(1), "failure", None)
    returns.loc[returns.delist_flag.eq(1), "ret"] = -0.8
    estimates = returns[["company_id", "date"]].assign(earnings_forecast_12m=7.0, n_analysts=2)
    traffic = keys.loc[keys.company_id.eq("A")].assign(web_traffic_index=np.arange(len(dates)) + 100.0)
    periods = pd.date_range("2012-12-31", periods=12, freq=pd.offsets.QuarterEnd())
    f = pd.DataFrame({
        "company_id": "B", "fiscal_period_end": periods,
        "report_date": periods + pd.Timedelta(days=20), "earnings": np.arange(1.0, 13.0),
        "book_equity": 120.0, "sales": 100.0, "total_assets": 240.0, "operating_cash_flow": 15.0,
    })
    return {
        "market_cap": keys.assign(market_cap=200.), "returns": returns,
        "sectors": pd.DataFrame({"company_id": ["A", "B"], "sector": ["Test", "Test"],
                                 "ipo_date": [dates[0], pd.Timestamp("2001-04-30")]}),
        "benchmark": keys[keys.company_id.eq("B")].assign(weight=1.),
        "benchmark_returns": pd.DataFrame({"date": dates, "bench_ret": -0.02}),
        "risk_free": pd.DataFrame({"date": dates, "rf": 0.001}),
        "liquidity": keys.assign(adv_usd_m=1.5), "estimates": estimates, "alt_data": traffic,
        "fundamentals": f,
    }


class DisclosureTests(unittest.TestCase):
    def test_late_older_quarter_completes_only_the_correct_vintage(self):
        f = monthly_fixture()["fundamentals"].iloc[:5].copy()
        f.loc[2, "report_date"] = pd.Timestamp("2014-02-01")  # June report arrives after December's.
        table = disclosure_snapshots(f.sample(frac=1, random_state=15)).set_index("disclosure_date")
        before = table.loc["2014-01-20"]
        after = table.loc["2014-02-01"]
        self.assertEqual(before.fiscal_period_end, pd.Timestamp("2013-12-31"))
        self.assertEqual(before.ttm_quarters_available, 3)
        self.assertTrue(pd.isna(before.earnings_ttm))
        self.assertEqual(after.fiscal_period_end, before.fiscal_period_end)
        self.assertEqual(after.report_date, before.report_date)
        self.assertEqual(after.ttm_quarters_available, 4)
        self.assertEqual(after.earnings_ttm, 2 + 3 + 4 + 5)
        self.assertEqual(after.earnings_change_yoy, 5 - 1)

    def test_anomalies_preserve_original_values_and_affect_only_dependent_features(self):
        f = monthly_fixture()["fundamentals"].copy()
        f.loc[5, ["earnings", "sales", "total_assets", "operating_cash_flow", "book_equity"]] = [
            -4., np.nan, -10., 30000., -30.
        ]
        snapshots = disclosure_snapshots(f)
        row = snapshots.iloc[5]
        self.assertEqual(row.operating_cash_flow, 30000.)
        self.assertEqual(row.operating_cash_flow_quality, "large_magnitude")
        self.assertTrue(pd.isna(row.operating_cash_flow_ttm))
        self.assertTrue(pd.isna(snapshots.iloc[8].operating_cash_flow_ttm))
        self.assertEqual(snapshots.iloc[9].operating_cash_flow_ttm, 60.)
        self.assertEqual(row.total_assets_quality, "invalid_sign")
        self.assertTrue(pd.isna(row.total_assets_usable))
        self.assertEqual(row.sales_quality, "missing")
        self.assertEqual(row.earnings_ttm, 3 + 4 + 5 - 4)
        self.assertEqual(row.book_equity_usable, -30.)

    def test_values_recorded_in_thousands_are_screened_only_for_positive_fields(self):
        f = monthly_fixture()["fundamentals"].copy()
        # Quarter 5 records assets and sales 1000x too small, as if entered in the wrong units.
        f.loc[5, ["total_assets", "sales"]] = [0.24, 0.1]
        # Cash flow and earnings can genuinely pass near zero and must stay usable.
        f.loc[6, ["operating_cash_flow", "earnings"]] = [0.01, 0.02]
        snapshots = disclosure_snapshots(f)
        row = snapshots.iloc[5]
        self.assertEqual(row.total_assets, 0.24)  # original value preserved
        self.assertEqual(row.total_assets_quality, "small_magnitude")
        self.assertEqual(row.sales_quality, "small_magnitude")
        self.assertTrue(pd.isna(row.total_assets_usable))
        self.assertTrue(pd.isna(row.sales_ttm))
        # A year later the bad quarter is the comparison point, so asset growth is unknown.
        self.assertTrue(pd.isna(snapshots.iloc[9].assets_year_ago))
        self.assertEqual(snapshots.iloc[10].assets_year_ago, 240.)
        near_zero = snapshots.iloc[6]
        self.assertEqual(near_zero.operating_cash_flow_quality, "ok")
        self.assertEqual(near_zero.earnings_quality, "ok")
        self.assertAlmostEqual(near_zero.operating_cash_flow_ttm, 15. * 3 + 0.01)


class TimingTests(unittest.TestCase):
    def test_full_panel_matches_inputs_physically_cut_at_decision(self):
        data = monthly_fixture()
        date = pd.Timestamp("2014-11-30")
        panel = build_panel(data, split="all")
        # Future disclosures, membership and returns are absent from the engine slice.
        truncated = build_panel(cut_data(data, date), split="all")
        pd.testing.assert_frame_equal(truncated, panel.query("date <= @date").reset_index(drop=True))
        new = panel.query("company_id == 'A'").iloc[0]
        self.assertTrue(pd.isna(new.ret) and pd.isna(new.report_date))
        self.assertFalse(new.eligible)
        dead = panel.query("company_id == 'A'").iloc[-1]
        self.assertEqual((dead.ret, dead.delist_reason), (-0.8, "failure"))
        self.assertFalse(dead.eligible)
        self.assertEqual(truncated.iloc[-1].split, "development")
        validation = build_panel(data, split="validation")
        self.assertEqual(validation.date.min(), pd.Timestamp("2014-12-31"))
        self.assertTrue((validation.holding_month >= "2015-01-31").all())

    def test_windows_do_not_bridge_gaps_or_cross_companies(self):
        data = monthly_fixture()
        gap = pd.Timestamp("2014-02-28")
        for key in ["market_cap", "returns", "estimates", "liquidity", "alt_data"]:
            frame = data[key]
            data[key] = frame[~(frame.company_id.eq("A") & frame.date.eq(gap))]
        e = data["estimates"]
        mask = e.company_id.eq("A") & (e.date == "2014-08-31")
        e.loc[mask, ["earnings_forecast_12m", "n_analysts"]] = [np.nan, 0]
        e.loc[e.company_id.eq("B") & e.date.eq("2014-10-31"), "earnings_forecast_12m"] = 9.
        traffic = data["alt_data"]
        data["alt_data"] = traffic[traffic.date != "2013-12-31"]
        r = data["returns"]
        r.loc[r.company_id.eq("B") & r.date.eq("2014-10-31"), "ret"] = 0.5
        panel = build_panel(data, split="all").set_index(["company_id", "date"])
        self.assertTrue(pd.isna(panel.loc[("A", "2014-03-31"), "forecast_revision_1m"]))
        self.assertTrue(pd.isna(panel.loc[("A", "2014-09-30"), "forecast_revision_1m"]))
        self.assertEqual(panel.loc[("A", "2014-09-30"), "analyst_change_1m"], 2)
        self.assertAlmostEqual(panel.loc[("B", "2014-10-31"), "forecast_revision_1m"], 2/200)
        self.assertTrue(pd.isna(panel.loc[("A", "2014-12-31"), "traffic_growth_yoy"]))
        self.assertTrue(pd.isna(panel.loc[("A", "2014-12-31"), "volatility_12m"]))
        self.assertTrue(pd.isna(panel.loc[("A", "2014-12-31"), "momentum_12_1"]))
        self.assertAlmostEqual(panel.loc[("B", "2014-10-31"), "momentum_12_1"], 0.98**12 - 1)
        self.assertAlmostEqual(panel.loc[("B", "2014-11-30"), "momentum_12_1"], 0.98**11 * 1.5 - 1)
        self.assertAlmostEqual(panel.loc[("B", "2014-10-31"), "reversal_1m"], -0.5)

    def test_publication_on_month_end_and_values_of_accounting_features(self):
        data = monthly_fixture()
        f = data["fundamentals"]
        # The Sep 2014 quarter publishes Oct 31. Newest and year-ago assets differ.
        f.loc[7, ["report_date", "total_assets"]] = [pd.Timestamp("2014-10-31"), 360.]
        panel = build_panel(data, split="development").set_index(["company_id", "date"])
        earlier = panel.loc[("B", "2014-09-30")]
        self.assertEqual(earlier.fiscal_period_end, pd.Timestamp("2014-06-30"))
        row = panel.loc[("B", "2014-10-31")]
        self.assertEqual(row.report_age_days, 0)
        self.assertEqual(row.earnings_ttm, 5 + 6 + 7 + 8)
        self.assertAlmostEqual(row.accruals_to_assets, (26 - 60) / 300)
        self.assertAlmostEqual(row.cash_flow_yield, 60 / 200)
        self.assertAlmostEqual(row.book_to_market, 120 / 200)
        self.assertAlmostEqual(row.seasonal_earnings_change_to_cap, (8 - 4) / 200)
        self.assertAlmostEqual(row.asset_growth_yoy, 0.5)
        self.assertAlmostEqual(row.forward_earnings_yield, 7 / 200)
        self.assertAlmostEqual(row.volatility_12m, 0.0)
        traffic = panel.loc[("A", "2014-10-31"), "traffic_growth_yoy"]
        self.assertAlmostEqual(traffic, 113 / 101 - 1)

    def test_join_key_errors_are_actionable(self):
        data = monthly_fixture()
        data["estimates"] = pd.concat([data["estimates"], data["estimates"].iloc[[0]]])
        with self.assertRaisesRegex(ValueError, "estimates:.*duplicate key"):
            build_panel(data)


class CourseDataTests(unittest.TestCase):
    def test_assets_recorded_1000x_too_small_do_not_reach_asset_growth(self):
        # C0007's Oct 2007 quarter (published Dec 5, 2007) records assets of 4.49 against
        # about 4,670 before and after. Unscreened, it reads as -99.9% asset growth.
        f = load_data(Path(__file__).resolve().parents[1] / "data")["fundamentals"]
        known = f.loc[f.company_id.eq("C0007") & f.report_date.le("2007-12-31")]
        current = disclosure_snapshots(known, latest_only=True).iloc[0]
        self.assertEqual(current.fiscal_period_end, pd.Timestamp("2007-10-31"))
        self.assertEqual(current.total_assets, 4.49)
        self.assertEqual(current.total_assets_quality, "small_magnitude")
        self.assertTrue(pd.isna(current.total_assets_usable / current.assets_year_ago - 1))

    def test_development_universe_and_benchmark_reproduction(self):
        data = load_data(Path(__file__).resolve().parents[1] / "data")
        p = build_panel(data)
        self.assertEqual((len(p), p.date.nunique(), p.eligible.sum()), (116083, 168, 84000))
        self.assertFalse(p.duplicated(["company_id", "date"]).any())
        self.assertEqual(p.holding_month.max(), pd.Timestamp("2014-12-31"))
        self.assertTrue(p.loc[p.report_date.notna(), "report_age_days"].ge(0).all())
        self.assertFalse(p.loc[p.date.lt("2012-01-01"), "traffic_available"].any())
        self.assertFalse(p.loc[~p.forecast_available, "forward_earnings_yield"].notna().any())
        self.assertTrue(np.isfinite(p[list(FEATURES)].stack().to_numpy()).all())
        # Audit the joins using observable benchmark returns (no strategy or signal evaluation).
        weights = data["benchmark"].copy()
        weights["date"] += pd.offsets.MonthEnd(1)
        obs = p.merge(weights, on=["company_id", "date"], how="left", suffixes=("", "_prior"))
        reproduced = (obs.ret * obs.weight_prior).groupby(obs.date).sum()
        expected = obs.groupby("date").bench_ret.first()
        np.testing.assert_allclose(reproduced, expected, atol=1e-13, rtol=0)


if __name__ == "__main__":
    unittest.main()
