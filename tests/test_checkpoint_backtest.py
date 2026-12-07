import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import fp_engine
from checkpoint.audit import reconcile
from checkpoint_risk.portfolio import TE_ANNUAL
from checkpoint.source import AUM, DECISIONS, HOLDINGS, ROOT, load_inputs


class CalendarTests(unittest.TestCase):
    def test_filter_numeric_poison_in_every_source_before_parsing(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            for name, (filename, info) in fp_engine.FILES.items():
                outcome = name in {"returns", "benchmark_returns", "risk_free"}
                measure = {"returns": "ret", "benchmark_returns": "bench_ret", "risk_free": "rf"}.get(name, "value")
                extra = ",fiscal_period_end" if name == "fundamentals" else ""
                fiscal = ",2014-09-30" if extra else ""
                (directory / filename).write_text(
                    f"{info},{measure}{extra}\n2014-11-30,1{fiscal}\n"
                    f"2014-12-31,{'2' if outcome else 'poison'}{fiscal}\n2015-01-31,poison{fiscal}\n")
            data = load_inputs(directory)
            for name, (_, info) in fp_engine.FILES.items():
                outcome = name in {"returns", "benchmark_returns", "risk_free"}
                self.assertEqual(len(data[name]), 2 if outcome else 1)
                self.assertEqual(data[name][info].max(), HOLDINGS[-1] if outcome else DECISIONS[-1])
            # December outcome values must actually be parsed.
            (directory / "risk_free.csv").write_text("date,rf\n2014-12-31,poison\n")
            with self.assertRaises(ValueError):
                load_inputs(directory)


class AccountingTests(unittest.TestCase):
    def test_terminal_loss_and_cash_reinvestment_change_the_next_trade(self):
        # B fails on the first holding date, and C enters the benchmark at that close.
        dates = pd.date_range("2000-01-31", "2001-02-28", freq=pd.offsets.MonthEnd())
        t0, t1, t2 = dates[-3:]
        benchmark = [(date, name, .5) for date in (t0, t1)
                     for name in ("A", "B" if date == t0 else "C")]
        observations = [(date, name, (-.5 if (date, name) == (t1, "B") else 0.), int((date, name) == (t1, "B")))
                        for date in dates for name in ("A", "B", "C") if (date, name) != (t2, "B")]
        sizes = [(date, name, 5000.) for date in (t0, t1) for name in ("A", "B", "C")]
        data = {
            "returns": pd.DataFrame(observations, columns=["date", "company_id", "ret", "delist_flag"]),
            "market_cap": pd.DataFrame(sizes, columns=["date", "company_id", "market_cap"]),
            "liquidity": pd.DataFrame(sizes, columns=["date", "company_id", "adv_usd_m"]),
            "benchmark": pd.DataFrame(benchmark, columns=["date", "company_id", "weight"]),
            "benchmark_returns": pd.DataFrame({"date": [t1, t2], "bench_ret": [-.25, 0.]}),
            "risk_free": pd.DataFrame({"date": [t1, t2], "rf": [0., 0.]}),
        }
        for name, (_, info) in fp_engine.FILES.items():
            if name not in data:
                data[name] = pd.DataFrame({info: pd.DatetimeIndex([])})
        targets = {
            t0: pd.Series({"A": .7, "B": .3}),
            t1: pd.Series({"A": .7, "C": .3}),
        }
        model = fp_engine.load_cost_model(ROOT / "data")
        monthly, _ = fp_engine.run_backtest(lambda _, t, current: targets[t], data, model, t0, t1,
                                              aum=AUM, verbose=False)
        positions = pd.concat(targets, names=["rebalance_date", "company_id"])
        with patch("checkpoint.audit.DECISIONS", pd.DatetimeIndex([t0, t1])), \
                patch("checkpoint.audit.HOLDINGS", pd.DatetimeIndex([t1, t2])):
            audited, holdings = reconcile(monthly, positions, data, model)
            self.assertAlmostEqual(audited.fund_gross[0], -.15)
            self.assertEqual(audited.held_delistings.tolist(), [1, 0])
            self.assertEqual(len(holdings), 4)
            self.assertAlmostEqual(audited.turnover[1], .5 * (.7 / .85 - .7 + .3 + .15 / .85))
            # Both traded stocks have zero volatility at t0. Each $200m trade pays half-spread.
            expected_cost = 2 * 200_000_000 * model.half_spread_bp(5000., 2000) / 1e4
            self.assertAlmostEqual(audited.cost_usd[0], expected_cost)
            changed = monthly.copy()
            changed.loc[1, "cost"] += .001
            with self.assertRaisesRegex(ValueError, "cost"):
                reconcile(changed, positions, data, model)


class SavedResultTests(unittest.TestCase):
    def test_saved_ledger_reprices_from_original_development_inputs(self):
        directory = ROOT / "checkpoint" / "results"
        date_columns = ["rebalance_date", "month"]
        monthly = pd.read_csv(directory / "monthly.csv", parse_dates=date_columns)
        ledger = pd.read_csv(directory / "holdings.csv.gz", parse_dates=date_columns)
        positions = ledger.set_index(["rebalance_date", "company_id"]).weight
        audited, rebuilt = reconcile(monthly, positions, load_inputs(ROOT / "data"),
                                     fp_engine.load_cost_model(ROOT / "data"))
        pd.testing.assert_frame_equal(ledger, rebuilt, check_exact=False, atol=1e-12, rtol=1e-10)
        np.testing.assert_allclose(monthly.cost_usd, audited.reconstructed_cost * AUM, atol=1e-5)

    def test_saved_portfolios_and_annual_figures_reconcile(self):
        directory = ROOT / "checkpoint" / "results"
        monthly = pd.read_csv(directory / "monthly.csv", parse_dates=["rebalance_date", "month"])
        holdings = pd.read_csv(directory / "holdings.csv.gz", parse_dates=["rebalance_date", "month"])
        report = json.loads((directory / "summary.json").read_text())
        self.assertTrue(pd.DatetimeIndex(monthly.month).equals(HOLDINGS))
        self.assertTrue(pd.DatetimeIndex(monthly.rebalance_date).equals(DECISIONS))
        self.assertFalse(holdings.duplicated(["rebalance_date", "company_id"]).any())
        self.assertTrue(holdings.weight.ge(0.).all())
        self.assertTrue((holdings.month == holdings.rebalance_date + pd.offsets.MonthEnd()).all())
        self.assertTrue(holdings.groupby("month").size().eq(500).all())
        self.assertEqual(report["member_months_audited"], len(holdings))
        totals = holdings.assign(gross=holdings.weight * holdings.total_return,
                                 benchmark=holdings.benchmark_weight * holdings.total_return,
                                 held=(holdings.weight > 0).astype(int),
                                 held_exits=(holdings.weight > 0) * holdings.delist_flag).groupby("month").sum(numeric_only=True)
        np.testing.assert_allclose(totals.weight, 1., atol=1e-6, rtol=0.)
        np.testing.assert_allclose(totals.benchmark_weight, 1.)
        np.testing.assert_allclose(totals.gross, monthly.fund_gross, atol=1e-12)
        np.testing.assert_allclose(totals.benchmark, monthly.benchmark, atol=1e-12)
        np.testing.assert_array_equal(totals.held, monthly.n_holdings)
        np.testing.assert_array_equal(totals.held_exits, monthly.held_delistings)
        np.testing.assert_allclose(monthly.active_gross - monthly.cost, monthly.active_net, atol=1e-12)
        engine = fp_engine.summarise(monthly, 0)
        for key, value in engine.items():
            if key != "run_seconds":
                if isinstance(value, str):
                    self.assertEqual(value, report[key])
                else:
                    self.assertAlmostEqual(value, report[key])
        self.assertAlmostEqual(report["net_active_usd_pa"], AUM * monthly.active_net.mean() * 12, places=5)
        excess = (totals.gross.to_numpy() - monthly.cost.to_numpy() - monthly.rf.to_numpy())
        self.assertAlmostEqual(report["sharpe_ratio_net"], np.sqrt(12) * excess.mean() / excess.std(ddof=1))
        self.assertEqual(report["predicted_te_ceiling_annual"], TE_ANNUAL)
        forecasts = monthly.predicted_te_annual
        self.assertTrue(forecasts.between(0, TE_ANNUAL + 1e-7).all())
        self.assertAlmostEqual(report["max_predicted_te_annual"], forecasts.max())


if __name__ == "__main__":
    unittest.main()
