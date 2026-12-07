# Replay the $1 billion development backtest

The saved results are the **final strategy** with a 4.5% predicted tracking-error ceiling. Since the November 30 checkpoint it has changed in five ways, each logged in [strategy_trials.csv](../signal_research/strategy_trials.csv):

- an accounting screen for values recorded 1000× too small;
- percentile-ranked signals;
- bets sized by stock-specific volatility;
- a risk model scaled by its recent forecast misses;
- a seed so that scale is already set when the sealed test starts a fresh run. It changes no number below.

The 2015–2020 validation, capacity and road to dollars are in [FINAL.md](FINAL.md).

| Development, Jan 2001 – Dec 2014, $1bn | Nov 30 checkpoint (5% ceiling) | Final strategy (4.5% ceiling) |
|---|---:|---:|
| Active return before costs | 4.96% | 4.90% |
| Trading costs | 0.69% | 0.54% |
| Active return after costs | 4.27% | 4.36% |
| Average predicted tracking error | 4.46% | 4.43% |
| Gross realized tracking error | 5.56% | 4.73% |
| Net information ratio | 0.77 | 0.92 |
| Net portfolio Sharpe | 0.586 | 0.617 |
| One-way turnover / active share | 93.6% / 86.5% | 97.2% / 74.8% |
| Mean transfer coefficient | 0.48 | 0.52 |
| Worst active drawdown | −18.2% | −14.0% |

Both runs have zero fallback rebalances. Net portfolio Sharpe is √12 × the mean of monthly net fund return less the risk-free rate, divided by its sample standard deviation.

From the repository root, in a Python environment:

```sh
python3 -m pip install -r checkpoint_risk/requirements.txt
python3 -m checkpoint.backtest
python3 -m unittest discover -s tests -p 'test_checkpoint_backtest.py' -v
```

The reference environment uses Python 3.14.5, NumPy 2.3.5, pandas 2.3.3, SciPy 1.16.3, and Clarabel 0.11.1. The saved-ledger test also replays positions and costs directly from the original development inputs without refitting the strategy.

The default writes [monthly.csv](results/monthly.csv), [holdings.csv.gz](results/holdings.csv.gz), and [summary.json](results/summary.json). Use `--output /tmp/cs4973-replay` to direct a full replay elsewhere. Compare numeric columns within floating-point tolerance across numerical libraries. The runner fixes the fund at $1 billion and the return period at January 2001 through December 2014 (168 months). Signal selection used the same development period, so these figures describe in-sample performance.

## Calendar and cash flows

The runner reads the ten supplied tables as strings and filters on each table's information date before numeric conversion. Fundamentals use publication date, the company roster uses IPO date, and monthly observations use month-end. Company total returns, benchmark returns, and risk-free returns run through December 31, 2014 to price the last holding month. All other inputs end November 30. For each callback, the unchanged instructor engine cuts every table at the rebalance date. The runner checks that boundary before calling the portfolio strategy.

The first decision on December 31, 2000 starts with the benchmark weights. Each target portfolio earns the next calendar month's total returns. A delisting earns its terminal return, and its remaining value becomes cash. All trades, including forced sales, are measured against drifted prior positions. The supplied cost model applies the dated half-spread and square-root impact to each trade at fixed $1 billion AUM. It accepts the trade size in dollars and ADV and market capitalization in millions. The engine deducts the trading cost once from that holding month's gross return.

## Files and independent checks

- **Monthly** contains the unchanged engine's fund, active and benchmark returns, risk-free return, cost, turnover, active share and holding count. Rates, weights and returns are decimal fractions. Added columns give the number of eligible members and held delistings, replicated benchmark return, independently reconstructed cost (fraction and dollars), and the strategy's ex-ante annual tracking error and transfer coefficient. Constraint diagnostics include the largest absolute active stock and sector weights, forced-exit weight, whether liquidity repair was needed, and total member trade weight above the ordinary limit.
- **Holdings** contains each decision's full benchmark membership, target and benchmark weights, subsequent total return and terminal flag. A zero target identifies an eligible stock outside the portfolio. Exiting the benchmark and delisting are distinct events.
- **Summary** uses the instructor's conventions. Annual active return and cost are 12 times their monthly arithmetic means. Net tracking error is the monthly sample standard deviation of net active return times the square root of 12. Net information ratio divides annual net active return by that tracking error. Annual one-way turnover includes the cash from delistings. The worst active drawdown compounds monthly net active returns against the running maximum of that series, as implemented in `fp_engine.summarise`. Annual dollar figures multiply the annual arithmetic rates by the fixed fund size. The mean predicted TE and gross realized TE can be compared on a before-costs basis. Diagnostic counts indicate available months.

Before saving, the runner checks all decision and holding dates, issuer eligibility, budget and actual holdings count. It independently prices each benchmark and portfolio from decision weights and the following month's total returns. A second position book reconstructs drift, cash, trades and turnover. It re-estimates volatility from up to 12 trailing month-ends (at least six returns), applies the supplied one-way cost schedule per trade, and reconciles gross and net P&L, active share and trading costs to the engine each month. A discrepancy aborts the run.
