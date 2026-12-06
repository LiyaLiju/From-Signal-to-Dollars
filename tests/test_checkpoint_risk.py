import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from checkpoint_risk.portfolio import AUM_M, ADV_LIMIT, NAME_LIMIT, SECTOR_LIMIT, TE_ANNUAL, build_weights
from checkpoint_risk.risk import fit_risk
from fp_engine import cut_data, load_cost_model, load_strategy, run_backtest
from signal_research.source import load_development


ROOT = Path(__file__).resolve().parents[1]


class RiskTests(unittest.TestCase):
    def test_specific_risk_short_histories_and_inverse(self):
        rng = np.random.default_rng(54)
        returns = pd.DataFrame(rng.normal(0.0, 0.1, (36, 6)), columns=list("ABCDEF"))
        returns["B"] = returns["A"] * 0.9 + returns["B"] * 0.1
        returns.loc[:30, "F"] = np.nan
        sector = pd.Series(["X", "Y", "Y", "Y", "Y", "X"], index=returns.columns)
        risk = fit_risk(returns, sector)
        self.assertEqual(risk.loadings.shape, (6, 5))
        np.testing.assert_allclose(risk.loadings[5], risk.loadings[0])
        self.assertAlmostEqual(risk.specific[5], risk.specific[0])
        cov = risk.loadings @ risk.loadings.T + np.diag(risk.specific)
        self.assertGreater(np.linalg.eigvalsh(cov).min(), 0)
        np.testing.assert_allclose(np.diag(cov)[:5], returns.iloc[:, :5].var())
        self.assertGreater(cov[0, 1], 0)
        alpha = np.arange(6) * .001
        raw = np.linalg.solve(cov, alpha)
        budget = np.linalg.solve(cov, np.ones(6))
        demand = raw - budget * (raw.sum() / budget.sum())
        np.testing.assert_allclose(risk.ideal_active(alpha), demand)
        self.assertAlmostEqual(risk.tracking_error(demand), np.sqrt(12 * demand @ cov @ demand))
        fallback = fit_risk(returns.iloc[:5], sector)
        np.testing.assert_allclose(fallback.specific, .08 ** 2)
        np.testing.assert_allclose(fallback.ideal_active(alpha), (alpha - alpha.mean()) / .08 ** 2)


def market(n):
    date = pd.Timestamp("2001-01-31")
    months = pd.date_range(end=date, periods=36, freq=pd.offsets.MonthEnd())
    ids = pd.Index([f"S{i:03}" for i in range(n)], name="company_id")
    sign = np.where(np.arange(n) % 2, 1., -1.)
    rng = np.random.default_rng(34)
    returns = np.outer(rng.normal(0., .12, 36), sign) + rng.normal(0., .02, (36, n))
    hist = pd.DataFrame(returns, index=months.rename("date"), columns=ids)
    snapshot = pd.DataFrame({"company_id": ids, "date": date})
    data = {
        "returns": hist.stack().rename("ret").reset_index(),
        "benchmark": snapshot.assign(weight=1 / n),
        "market_cap": snapshot.assign(market_cap=1_000.),
        "liquidity": snapshot.assign(adv_usd_m=2_000.),
        "sectors": pd.DataFrame({"company_id": ids, "ipo_date": months[0],
                                 "sector": [f"Sector {i % 3}" for i in range(n)]}),
    }
    return date, data, pd.Series(1 / n, index=ids), pd.DataFrame({"alpha": .1 * sign}, index=ids)


class PortfolioTests(unittest.TestCase):
    def test_binding_te_and_sector_and_member_trade_limits(self):
        date, data, bench, forecasts = market(60)
        data["liquidity"].loc[0, "adv_usd_m"] = 0.25
        w, d = build_weights(data, date, bench, forecasts)
        np.testing.assert_array_equal(w.index, bench.index)
        self.assertAlmostEqual(w.sum(), 1.)
        self.assertGreaterEqual(w.min(), 0.)
        active = w - bench
        self.assertLessEqual(active.abs().max(), NAME_LIMIT + 1e-7)
        sectors = data["sectors"].set_index("company_id").sector
        self.assertLessEqual(active.groupby(sectors).sum().abs().max(), SECTOR_LIMIT + 1e-7)
        self.assertLessEqual(abs(active.iloc[0]), ADV_LIMIT * .25 / AUM_M + 1e-7)
        self.assertAlmostEqual(d["predicted_te_annual"], TE_ANNUAL, places=5)
        self.assertFalse(d["liquidity_repair"])
        self.assertTrue(np.isfinite(d["transfer_coefficient"]))

    def test_trades_use_drift_and_exit_proceeds(self):
        date, data, bench, forecasts = market(10)
        forecasts["alpha"] = 0.
        drift = bench.copy()
        drift.iloc[0] += .009
        drift.iloc[1] -= .009
        w, d = build_weights(data, date, drift, forecasts)
        np.testing.assert_allclose(w, drift, atol=1e-7)
        self.assertTrue(np.isnan(d["transfer_coefficient"]))

        # An exited holding and uninvested cash must both get redeployed.
        drift = bench * .75
        drift.loc["EXIT"] = .20
        data["liquidity"]["adv_usd_m"] = .5
        w, d = build_weights(data, date, drift, forecasts)
        self.assertNotIn("EXIT", w.index)
        self.assertAlmostEqual(d["forced_exit_weight"], .20)
        self.assertAlmostEqual(w.sum(), 1.)
        self.assertTrue(d["liquidity_repair"])
        # Fully allocating 25% over ten names needs at least this much excess.
        minimum = .25 - 10 * ADV_LIMIT * .5 / AUM_M
        self.assertAlmostEqual(d["member_adv_excess_weight"], minimum, places=6)
        self.assertLessEqual(d["predicted_te_annual"], TE_ANNUAL + 1e-7)

    def test_missing_size_inputs_take_the_monthly_median(self):
        date, data, bench, forecasts = market(10)
        baseline, _ = build_weights(data, date, bench, forecasts)
        data["market_cap"].loc[0, "market_cap"] = np.nan
        data["liquidity"].loc[1, "adv_usd_m"] = 0.
        data["liquidity"] = data["liquidity"].drop(index=2)
        w, _ = build_weights(data, date, bench, forecasts)
        pd.testing.assert_series_equal(w, baseline, atol=1e-7)


class StrategyTests(unittest.TestCase):
    def test_failed_month_holds_surviving_positions(self):
        date, data, bench, _ = market(4)
        build = load_strategy(ROOT / "strategy.py")
        build.__globals__["build_weights"] = lambda *args: 1 / 0
        current = pd.Series({"S000": .5, "S001": .3, "EXIT": .2})
        with self.assertWarns(UserWarning):
            w = build(data, date, current)
        pd.testing.assert_series_equal(w, pd.Series({"S000": .625, "S001": .375, "S002": 0., "S003": 0.},
                                                    name="weight").rename_axis("company_id"))
        self.assertEqual(build.__globals__["last_diagnostics"](), {"fallback": True})
        with self.assertWarns(UserWarning):
            w = build(data, date, pd.Series(dtype=float))
        pd.testing.assert_series_equal(w, bench.rename("weight"))


class EngineTests(unittest.TestCase):
    def test_development_engine_and_asof_invariance(self):
        # The fixed loader drops out-of-range dates before numeric conversion.
        development, _ = load_development(ROOT / "data")
        date = pd.Timestamp("2000-12-31")
        later = pd.Timestamp("2001-02-28")
        sample = cut_data(development, later)
        known = cut_data(sample, date)
        drift = known["benchmark"].loc[lambda f: f.date.eq(date)].set_index("company_id").weight
        build = load_strategy(ROOT / "strategy.py")
        baseline = build(known, date, drift)
        first = build.__globals__["last_diagnostics"]()
        # Future rows include dates absent at decision time. Perturb inputs used by
        # risk, transaction costs and alpha, then call a fresh strategy module.
        for table, col, val in [("returns", "ret", 50.), ("benchmark", "weight", 0.),
                                ("estimates", "earnings_forecast_12m", 1e12),
                                ("liquidity", "adv_usd_m", 1e9), ("market_cap", "market_cap", -1.),
                                ("fundamentals", "total_assets", 1e15)]:
            info = "report_date" if table == "fundamentals" else "date"
            sample[table].loc[sample[table][info] > date, col] = val
        fresh = load_strategy(ROOT / "strategy.py")
        pd.testing.assert_series_equal(baseline, fresh(sample, date, drift))
        self.assertEqual(first, fresh.__globals__["last_diagnostics"]())
        sample = cut_data(development, later)
        months, summary = run_backtest(build, sample, load_cost_model(ROOT / "data"),
                                       date, pd.Timestamp("2001-01-31"), verbose=False)
        self.assertEqual(summary["months"], 2)
        self.assertEqual(months.month.iloc[-1], later)
        self.assertTrue((months.fund_net <= months.fund_gross).all())
        self.assertLessEqual(build.__globals__["last_diagnostics"]()["predicted_te_annual"],
                             TE_ANNUAL + 1e-7)


class StrategyLoadingTests(unittest.TestCase):
    def test_strategy_loads_from_a_runner_in_another_folder(self):
        # A grader may keep its own copy of the engine elsewhere. Run that copy in an
        # isolated interpreter (-I: no current folder or PYTHONPATH on the import path).
        with tempfile.TemporaryDirectory() as grader:
            shutil.copy(ROOT / "fp_engine.py", grader)
            code = ("import sys; sys.path.insert(0, sys.argv[1]); import fp_engine; "
                    "build = fp_engine.load_strategy(sys.argv[2]); "
                    "print(callable(build), callable(build.__globals__['last_diagnostics']))")
            result = subprocess.run([sys.executable, "-I", "-B", "-c", code, grader, str(ROOT / "strategy.py")],
                                    cwd=grader, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "True True")


if __name__ == "__main__":
    unittest.main()
