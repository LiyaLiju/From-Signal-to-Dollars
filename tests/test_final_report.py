import unittest

import numpy as np
import pandas as pd

from checkpoint.final_report import paper_long_short, period_stats


class FinalReportTests(unittest.TestCase):
    def test_paper_long_short_is_top_minus_bottom_quintile_next_month(self):
        date = pd.Timestamp("2010-01-31")
        ids = [f"C{i}" for i in range(10)]
        scores = pd.DataFrame({"rebalance_date": date, "company_id": ids, "score": np.arange(10.)})
        returns = pd.DataFrame({"date": pd.Timestamp("2010-02-28"), "company_id": ids,
                                "ret": np.arange(10.) / 100})
        row = paper_long_short(scores, returns).iloc[0]
        # Quintiles of 0..9: bottom {0, 1}, top {8, 9}.
        self.assertAlmostEqual(row.paper_top, .085)
        self.assertAlmostEqual(row.paper_bottom, .005)
        self.assertAlmostEqual(row.paper_long_short, .08)

    def test_period_stats_annualizes_like_the_engine(self):
        months = pd.date_range("2001-01-31", periods=24, freq=pd.offsets.MonthEnd())
        active = np.tile([.01, -.005], 12)
        monthly = pd.DataFrame({"month": months, "fund_net": .01 + active, "fund_gross": .011 + active,
                                "benchmark": .01, "rf": .002, "active_gross": active + .001,
                                "active_net": active, "cost": .001, "turnover": .1,
                                "active_share": .7, "n_holdings": 100})
        stats = period_stats(monthly, aum=2e9)
        self.assertAlmostEqual(stats["active_net_pa"], 12 * active.mean())
        self.assertAlmostEqual(stats["net_active_usd_pa"], 2e9 * 12 * active.mean())
        self.assertAlmostEqual(stats["realized_te_net_pa"], np.sqrt(12) * active.std(ddof=1))
        self.assertAlmostEqual(stats["cost_pa"], .012)


if __name__ == "__main__":
    unittest.main()
