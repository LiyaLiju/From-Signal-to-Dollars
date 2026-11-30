import csv
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from fp_engine import FILES
from signal_research.__main__ import load_registry
from signal_research.metrics import align_outcomes, cross_section, hac_mean
from signal_research.source import load_development


class SourceAndOutcomeTests(unittest.TestCase):
    def test_future_numeric_poison_and_separation_of_last_outcome(self):
        with tempfile.TemporaryDirectory() as folder:
            data_dir = Path(folder)
            for name, (filename, info) in FILES.items():
                dates = ["2014-11-30", "2014-12-31", "2015-01-31"]
                if name == "returns":
                    text = ("company_id,date,ret,delist_flag,delist_reason\n"
                            "A,1999-12-31,.03,0,\nA,2014-11-30,.01,0,\n"
                            "A,2014-12-31,-.9,1,failure\nA,2015-01-31,poison,poison,\n")
                elif name == "fundamentals":
                    # A timely fiscal quarter but a publication after the last decision.
                    text = ("company_id,report_date,fiscal_period_end,earnings\n"
                            "A,2014-11-30,2014-09-30,5\nA,2014-12-01,2014-09-30,poison\n")
                else:
                    text = f"{info},measure\n" + "\n".join(f"{d},{v}" for d, v in
                                                        zip(dates, ["1", "poison", "poison"])) + "\n"
                (data_dir / filename).write_text(text)
            data, outcomes = load_development(data_dir)
            self.assertEqual(data["returns"].date.min(), pd.Timestamp("1999-12-31"))
            for name, (_, info) in FILES.items():
                self.assertEqual(data[name][info].max(), pd.Timestamp("2014-11-30"))
            self.assertEqual(data["fundamentals"].earnings.tolist(), [5])
            self.assertEqual(outcomes.next_return.tolist(), [.01, -.9])
            self.assertEqual(outcomes.next_delist.tolist(), [0, 1])
            with (data_dir / "returns.csv").open("a") as handle:
                handle.write("B,2014-12-31,poison,0,\n")
            with self.assertRaises(ValueError):
                load_development(data_dir)

    def test_decision_universe_keeps_terminal_outcome_and_rejects_missing(self):
        date = pd.Timestamp("2014-11-30")
        next_month = pd.Timestamp("2014-12-31")
        panel = pd.DataFrame({"company_id": ["A", "B"], "date": date,
                              "holding_month": next_month, "eligible": [True, False]})
        returns = pd.DataFrame({"company_id": ["A", "A", "B"],
                                "holding_month": [date, next_month, next_month],
                                "next_return": [.1, -.95, .4], "next_delist": [0, 1, 0]})
        observation = align_outcomes(panel, returns)
        self.assertEqual(observation.company_id.tolist(), ["A"])
        self.assertEqual(observation.next_return.tolist(), [-.95])
        self.assertEqual(observation.next_delist.tolist(), [1])
        with self.assertRaisesRegex(ValueError, "Missing or invalid"):
            align_outcomes(panel, returns.drop(index=1))
        with self.assertRaisesRegex(ValueError, "calendar month"):
            align_outcomes(panel.assign(holding_month=date), returns)


class MetricTests(unittest.TestCase):
    def test_register_has_all_candidate_directions_once(self):
        trials = load_registry()
        self.assertEqual(len(trials), 14)
        self.assertEqual(set(trials.loc[trials.direction < 0, "signal"]),
                         {"volatility_12m", "asset_growth_yoy", "accruals_to_assets"})

    def test_leg_returns_average_ranks_and_boundary_ties(self):
        score = pd.Series([0.] * 5 + [1.] * 3 + list(range(2, 16)) + [16.] * 3 + [17.] * 5)
        returns = score / 100
        flags = pd.Series(0, index=score.index)
        metrics = cross_section(score, returns, flags)
        self.assertEqual(metrics["target_per_tail"], 6)
        self.assertEqual((metrics["bottom_n"], metrics["top_n"]), (5, 5))
        self.assertAlmostEqual(metrics["ic"], 1.)
        self.assertAlmostEqual(metrics["spread"], .17)
        order = score.sample(frac=1, random_state=3).index
        shuffled = cross_section(score.loc[order], returns.loc[order], flags.loc[order])
        for key in metrics:
            if isinstance(metrics[key], float):
                self.assertAlmostEqual(shuffled[key], metrics[key])
            else:
                self.assertEqual(shuffled[key], metrics[key])

    def test_sparse_or_tied_scores_do_not_manufacture_trades(self):
        score = pd.Series([-1] * 3 + [0] * 44 + [1] * 3, dtype=float)
        outcome = pd.Series(np.linspace(-.1, .1, len(score)))
        flags = pd.Series(0, index=score.index)
        sparse = cross_section(score, outcome, flags)
        self.assertTrue(np.isfinite(sparse["ic"]))
        self.assertTrue(np.isnan(sparse["spread"]))
        self.assertEqual(sparse["spread_status"], "too_few_tail_names")
        constant = cross_section(score * 0, outcome, flags)
        self.assertEqual(constant["ic_status"], "constant_score")
        self.assertEqual((constant["top_n"], constant["bottom_n"]), (0, 0))
        masked = cross_section(score.where(score.index < 22), outcome, flags)
        self.assertEqual((masked["ic_status"], masked["scored"]), ("too_few_scores", 22))
        self.assertAlmostEqual(masked["coverage"], 22 / 50)

    def test_hac_matches_direct_calendar_distance_kernel_with_gaps(self):
        dates = pd.date_range("2005-01-31", periods=25, freq=pd.offsets.MonthEnd())
        positions = np.array([0, 1, 2, 4, 5, 6, 8, 9, 12, 14, 15, 17, 24])
        values = np.array([-.03, .1, .2, .04, .09, -.02, -.07, -.12, .15, .13, .08, -.13, .1])
        sample = pd.Series(values, index=dates[positions])
        result = hac_mean(sample)
        distance = np.abs(np.subtract.outer(positions, positions))
        kernel = np.maximum(1 - distance / 7, 0)
        centered = values - values.mean()
        expected_se = np.sqrt(centered @ kernel @ centered / (len(values) * (len(values) - 1)))
        self.assertAlmostEqual(result["hac_se"], expected_se)
        self.assertAlmostEqual(result["hac_t"], values.mean() / expected_se)
        self.assertAlmostEqual(result["ci95_low"], values.mean() - 1.96 * expected_se)
        self.assertTrue(np.isnan(hac_mean(sample.iloc[:11])["hac_t"]))
        self.assertTrue(np.isnan(hac_mean(sample * 0 + .2)["hac_t"]))


class ReplayArtifactTests(unittest.TestCase):
    def test_saved_monthly_and_summary_cover_all_registered_trials(self):
        root = Path(__file__).resolve().parents[1] / "signal_research"
        monthly = pd.read_csv(root / "results" / "monthly.csv")
        summary = pd.read_csv(root / "results" / "summary.csv").set_index("signal")
        register = load_registry().signal.tolist()
        self.assertEqual(set(monthly.signal), set(register))
        self.assertEqual(set(summary.index), set(register))
        self.assertFalse(monthly.duplicated(["signal", "holding_month"]).any())
        self.assertEqual(monthly.groupby("signal").size().tolist(), [168] * len(register))
        self.assertTrue(monthly.eligible.eq(500).all())
        self.assertEqual((monthly.holding_month.min(), monthly.holding_month.max()),
                         ("2001-01-31", "2014-12-31"))
        for signal, group in monthly.groupby("signal"):
            row = summary.loc[signal]
            self.assertEqual(group.ic.count(), row.ic_months)
            self.assertEqual(group.spread.count(), row.spread_months)
            self.assertAlmostEqual(group.spread.mean(), row.spread_mean)
            self.assertEqual(row.passes_spread_t_gt_3, row.spread_hac_t > 3)

    def test_saved_forward_yield_matches_direct_raw_file_calculation(self):
        root = Path(__file__).resolve().parents[1]
        decision, holding = "2014-11-30", "2014-12-31"

        def at(table, date):
            with (root / "data" / f"{table}.csv").open(newline="") as source:
                return {r["company_id"]: r for r in csv.DictReader(source) if r["date"] == date}

        benchmark = at("benchmark", decision)
        estimates = at("estimates", decision)
        caps = at("market_cap", decision)
        outcomes = at("returns", holding)
        scores = {}
        for company in benchmark:
            forecast = estimates[company]["earnings_forecast_12m"]
            if forecast and int(estimates[company]["n_analysts"]) > 0:
                scores[company] = float(forecast) / float(caps[company]["market_cap"])
        ordered = sorted(scores, key=scores.get)
        k = len(ordered) // 5
        # For this reference month, both yield boundaries are distinct.
        self.assertLess(scores[ordered[k-1]], scores[ordered[k]])
        self.assertLess(scores[ordered[-k-1]], scores[ordered[-k]])
        returns = pd.Series({c: float(outcomes[c]["ret"]) for c in ordered})
        spread = returns.loc[ordered[-k:]].mean() - returns.loc[ordered[:k]].mean()
        ic = np.corrcoef(pd.Series(scores).loc[ordered].rank(), returns.rank())[0, 1]
        ledger = pd.read_csv(root / "signal_research" / "results" / "monthly.csv")
        row = ledger[(ledger.signal == "forward_earnings_yield") & (ledger.holding_month == holding)].iloc[0]
        self.assertEqual((row.eligible, row.scored), (len(benchmark), len(ordered)))
        self.assertEqual(row.eligible_delistings, sum(int(outcomes[c]["delist_flag"]) for c in benchmark))
        self.assertAlmostEqual(row.spread, spread)
        self.assertAlmostEqual(row.ic, ic)


if __name__ == "__main__":
    unittest.main()
