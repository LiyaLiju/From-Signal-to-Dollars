import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import pandas as pd

from checkpoint_risk.calibration import RiskCalibration
from checkpoint_risk.portfolio import AUM_M, ADV_LIMIT, NAME_LIMIT, SECTOR_LIMIT, TE_ANNUAL, build_weights, fallback_weights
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
        doubled = risk.scaled(2.)
        self.assertAlmostEqual(doubled.tracking_error(demand), 2 * risk.tracking_error(demand))
        np.testing.assert_allclose(doubled.ideal_active(alpha), risk.ideal_active(alpha) / 4)


class CalibrationTests(unittest.TestCase):
    MONTHS = pd.date_range("2000-01-31", periods=45, freq=pd.offsets.MonthEnd())
    RAW_TE = .01 * np.sqrt(12)  # 1% a month

    def setUp(self):
        rng = np.random.default_rng(11)
        self.active = rng.normal(0., .015, len(self.MONTHS))
        bench = rng.normal(.01, .04, len(self.MONTHS))
        self.data = {
            "returns": pd.DataFrame({"date": self.MONTHS, "company_id": "A", "ret": bench + self.active}),
            "benchmark_returns": pd.DataFrame({"date": self.MONTHS, "bench_ret": bench}),
        }

    def scales(self, calibration, dates, raw_te=RAW_TE):
        out = []
        for date in dates:
            known = {name: table.loc[table.date <= date] for name, table in self.data.items()}
            out.append(calibration.scale(known, date))
            # B is dust; the decision holds only A for the following month.
            calibration.record(date, pd.Series({"A": 1., "B": 1e-13}), raw_te)
        return out

    def test_scale_is_recent_root_mean_square_miss(self):
        calibration = RiskCalibration()
        scales = self.scales(calibration, self.MONTHS)
        # The decision at month j has seen months 1..j realize.
        np.testing.assert_array_equal(scales[:12], 1.)
        for j in (12, 30, 44):
            z = self.active[max(1, j - 35):j + 1] / .01
            self.assertAlmostEqual(scales[j], np.sqrt(np.mean(z ** 2)))
        self.assertGreater(min(scales[12:]), 1.)  # a 1.5% miss against a 1% forecast
        # Restarting from an earlier date forgets later decisions.
        self.assertEqual(calibration.scale(self.data, self.MONTHS[5]), 1.)

    def test_seed_fills_unobserved_months_and_never_looks_ahead(self):
        seed = {month: 2. for month in self.MONTHS[:20]}
        # Fresh run at month 24: 20 seeded months (z = 2) are all in the past.
        self.assertAlmostEqual(RiskCalibration(seed).scale(self.data, self.MONTHS[24]), 2.)
        # At month 10 only 11 seeded months have happened: too few, so no scaling.
        self.assertEqual(RiskCalibration(seed).scale(self.data, self.MONTHS[10]), 1.)
        # The run's own observations (months 1-20 here) replace seeded values for those months.
        covered = {month: 2. for month in self.MONTHS[1:21]}
        own = self.scales(RiskCalibration(covered), self.MONTHS[:21])[-1]
        self.assertAlmostEqual(own, self.scales(RiskCalibration({}), self.MONTHS[:21])[-1])

    def test_shipped_seed_covers_the_36_months_before_the_sealed_test(self):
        from checkpoint_risk.calibration import load_seed
        seed = load_seed()
        self.assertEqual(len(seed), 36)
        self.assertEqual((min(seed), max(seed)), (pd.Timestamp("2018-01-31"), pd.Timestamp("2020-12-31")))
        self.assertEqual(load_seed(ROOT / "no-such-file.json"), {})
        # Development and validation decisions see none of it.
        self.assertEqual(RiskCalibration().scale(self.data, pd.Timestamp("2017-12-31")), 1.)

    def test_scale_is_clipped(self):
        self.assertEqual(self.scales(RiskCalibration(), self.MONTHS[:14], raw_te=1e-4)[-1], 2.)
        self.assertEqual(self.scales(RiskCalibration(), self.MONTHS[:14], raw_te=10.)[-1], .5)
        # A zero forecast (benchmark holding) gives no observation.
        self.assertEqual(self.scales(RiskCalibration(), self.MONTHS[:20], raw_te=0.)[-1], 1.)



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
        self.assertEqual(d["risk_scale"], 1.)

        # Doubling modeled risk halves the raw-model risk the optimizer may take.
        w, d = build_weights(data, date, bench, forecasts, risk_scale=2.)
        self.assertAlmostEqual(d["predicted_te_annual"], TE_ANNUAL, places=5)
        self.assertAlmostEqual(d["raw_predicted_te_annual"], TE_ANNUAL / 2, places=5)
        self.assertAlmostEqual(fit_risk(data["returns"].pivot(index="date", columns="company_id", values="ret"),
                                        sectors).tracking_error((w - bench).to_numpy()), TE_ANNUAL / 2, places=5)
        with self.assertRaisesRegex(ValueError, "risk_scale"):
            build_weights(data, date, bench, forecasts, risk_scale=0.)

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
    def test_solver_failure_rejects_over_budget_holdings_and_reports_trades(self):
        date, data, bench, forecasts = market(60)
        current = bench + np.where(np.arange(len(bench)) % 2, .004, -.004)
        returns = data["returns"].pivot(index="date", columns="company_id", values="ret")
        sector = data["sectors"].set_index("company_id").sector
        risk = fit_risk(returns, sector)
        self.assertGreater(risk.tracking_error((current - bench).to_numpy()), TE_ANNUAL)
        data["liquidity"]["adv_usd_m"] = 1.
        build = load_strategy(ROOT / "strategy.py")
        failed_solver = Mock(side_effect=RuntimeError("forced solver failure"))
        build.__globals__["build_weights"] = failed_solver
        with patch.object(build.__globals__["_alpha"], "forecast", return_value=forecasts), \
                self.assertWarnsRegex(UserWarning, "forced solver failure"):
            weights = build(data, date, current)
        failed_solver.assert_called_once()
        pd.testing.assert_series_equal(weights, bench.rename("weight"))
        diag = build.__globals__["last_diagnostics"]()
        self.assertTrue(diag["fallback"])
        self.assertAlmostEqual(diag["predicted_te_annual"], risk.tracking_error((weights - bench).to_numpy()))
        self.assertTrue(diag["liquidity_repair"])
        self.assertAlmostEqual(diag["member_adv_excess_weight"], 60 * (.004 - .2 / AUM_M))

    def test_fallback_preserves_verified_carry_after_an_exit(self):
        date, data, bench, _ = market(60)
        carry = bench + np.where(np.arange(len(bench)) % 2, .001, -.001)
        current = carry * .98
        current.loc["EXIT"] = .02
        weights, diag = fallback_weights(data, date, current)
        pd.testing.assert_series_equal(weights, carry.rename("weight"))
        history = data["returns"].pivot(index="date", columns="company_id", values="ret")
        risk = fit_risk(history, data["sectors"].set_index("company_id").sector)
        expected = risk.tracking_error((weights - bench).to_numpy())
        self.assertGreater(expected, 0.)
        self.assertLess(expected, TE_ANNUAL)
        self.assertAlmostEqual(diag["predicted_te_annual"], expected)
        self.assertAlmostEqual(diag["forced_exit_weight"], .02)
        self.assertAlmostEqual(diag["member_adv_excess_weight"], 0.)

    def test_fallback_rejects_unverifiable_risk_and_allocation_breaches(self):
        date, data, bench, _ = market(60)
        safe = bench + np.where(np.arange(len(bench)) % 2, .001, -.001)
        name_breach = bench.copy()
        name_breach.iloc[0] += .03
        name_breach.iloc[1:4] -= .01
        sector_breach = bench + np.choose(np.arange(len(bench)) % 3, [.004, -.002, -.002])
        missing_returns = dict(data)
        del missing_returns["returns"]
        missing_sector_dates = dict(data, sectors=data["sectors"].drop(columns="ipo_date"))
        unknown_sector = dict(data, sectors=data["sectors"].iloc[1:])
        for inputs, current in [(missing_returns, safe), (missing_sector_dates, safe), (unknown_sector, safe),
                                (data, name_breach), (data, sector_breach), (data, pd.Series(dtype=float))]:
            with self.subTest():
                weights, diag = fallback_weights(inputs, date, current)
                pd.testing.assert_series_equal(weights, bench.rename("weight"))
                self.assertEqual(diag["predicted_te_annual"], 0.)
        data["liquidity"]["adv_usd_m"] = np.nan
        _, diag = fallback_weights(data, date, name_breach)
        self.assertTrue(np.isnan(diag["member_adv_excess_weight"]))

        data["benchmark"].loc[0, "weight"] = np.nan
        with self.assertRaisesRegex(ValueError, "current benchmark"):
            fallback_weights(data, date, safe)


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
        self.assertEqual(first["risk_scale"], 1.)  # no completed months to calibrate on
        sample = cut_data(development, later)
        months, summary = run_backtest(build, sample, load_cost_model(ROOT / "data"),
                                       date, pd.Timestamp("2001-01-31"), verbose=False)
        self.assertEqual(summary["months"], 2)
        self.assertEqual(months.month.iloc[-1], later)
        self.assertTrue((months.fund_net <= months.fund_gross).all())
        self.assertLessEqual(build.__globals__["last_diagnostics"]()["predicted_te_annual"],
                             TE_ANNUAL + 1e-7)


class StrategyLoadingTests(unittest.TestCase):
    def test_strategy_loads_when_another_module_named_data_exists(self):
        # A grader or another strategy may already have imported its own "data" module.
        code = ("import sys, types; sys.modules['data'] = types.ModuleType('data'); "
                "sys.path.insert(0, sys.argv[1]); import fp_engine; "
                "build = fp_engine.load_strategy(sys.argv[2]); print(callable(build))")
        result = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(ROOT), str(ROOT / "strategy.py")],
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "True")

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
