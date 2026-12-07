# CS 4973 Final Project: Data and Tools

This folder contains everything your group needs for the final project, "From Signal to Dollars".

| Item | What it is |
| --- | --- |
| `data/` | the dataset: ten CSV files plus `cost_model.py` |
| `fp_engine.py` | the backtest engine used by both the practice runner and the sealed test |
| `run_practice.py` | runs your `strategy.py` through the released years, exactly as the sealed test will |
| `example_strategy.py` | a deliberately simple strategy that shows the required interface |
| `terminal/` | local Bloomberg-style data explorer for all ten datasets |

Install: `pip install -r requirements.txt`. The engine needs only numpy and pandas, but **our `strategy.py` also needs scipy and the Clarabel conic solver**, so the sealed test must install all four. `checkpoint_risk/requirements.txt` pins the exact versions behind every reported number (Python 3.14.5, NumPy 2.3.5, pandas 2.3.3, SciPy 1.16.3, Clarabel 0.11.1).

## Group 1 results at a glance

**The strategy:**
- **Signals:** low asset growth, high cash-flow yield and high forward earnings yield, each converted to percentile ranks and averaged.
- **Expected returns:** `alpha = 0.03 × stock-specific volatility × score`.
- **Risk model:** a 5-factor statistical model on 36 months, scaled by its own recent forecast misses.
- **Portfolio:** the Clarabel optimizer maximizes alpha minus trading costs under:
  - a **4.5% predicted tracking-error ceiling**;
  - ±2% per stock and ±5% per sector against the benchmark;
  - trades of at most 20% of daily volume;
  - long-only, fully invested, on a $1bn fund.

| $1bn fund, after costs | Development 2001–2014 | Validation 2015–2020 |
|---|---:|---:|
| Active return vs benchmark (t-stat) | **+4.36%** (3.45) | **−1.92%** (−1.00) |
| Dollars a year | +$43.6m | −$19.2m |
| Active return before costs / trading costs | 4.90% / 0.54% | −1.53% / 0.39% |
| Predicted / realized tracking error | 4.43% / 4.73% | 4.45% / 4.68% |
| Information ratio | 0.92 | −0.41 |
| Turnover / active share | 97% / 75% | 91% / 82% |
| Worst drawdown vs benchmark | −14.0% | −15.6% |
| Fund / benchmark return per year | 11.4% / 7.1% | 11.7% / 13.6% |
| Net portfolio Sharpe | 0.617 | 0.689 |

**In one paragraph:**
- Three of the 14 registered signals passed t > 3 on 2001–2014.
- The optimized long-only fund beat the benchmark by 4.4% a year after costs, about 70% of it from stock selection beyond sector, size, value, momentum and beta tilts.
- On 2015–2020, which we held back, all three signals faded, and the fund trailed the benchmark by 1.9% a year.
- The risk model stayed accurate (4.45% predicted, 4.68% realized), within the ~5% mandate.
- Capacity is about $5bn, limited by ownership rather than trading costs.
- We tried 29 things in total ([trials.csv](signal_research/trials.csv), [strategy_trials.csv](signal_research/strategy_trials.csv)).
- **Our sealed-test forecast for 2021–2025:** about −0.5% a year after costs (90% range −4.5% to +3.5%) at about 4.5% tracking error (3.7%–5.4%).

Full details: [checkpoint/FINAL.md](checkpoint/FINAL.md).

![Cumulative net active return](checkpoint/final/charts/cumulative_active.png)
![Road to dollars](checkpoint/final/charts/road_to_dollars.png)
![Signals: research vs validation](checkpoint/final/charts/signal_validation.png)
![Predicted vs realized tracking error](checkpoint/final/charts/tracking_error.png)
![Attribution](checkpoint/final/charts/attribution.png)
![Capacity](checkpoint/final/charts/capacity.png)

## Group 1: reproducing our numbers

Run all commands from the repository root after `pip install -r requirements.txt`.

| What | Command | Results |
|---|---|---|
| Signal research (14 registered signals, 2001–2014) | `python -m signal_research` | [REPORT.md](signal_research/results/REPORT.md), [trials.csv](signal_research/trials.csv) |
| 2015–2020 validation of the 3 selected signals (IC, spread, t) | `python -m signal_research.validation` | [results/validation/](signal_research/results/validation), table in [FINAL.md](checkpoint/FINAL.md) |
| Strategy variations tried (15) | logged, not rerun | [strategy_trials.csv](signal_research/strategy_trials.csv) |
| $1bn development backtest, audited | `python -m checkpoint.backtest` | [checkpoint/README.md](checkpoint/README.md), [results/](checkpoint/results) |
| Return attribution | `python -m checkpoint.attribution` | [ATTRIBUTION.md](checkpoint/ATTRIBUTION.md) |
| 2015–2020 validation, road to dollars, capacity, sealed-test forecast | `python -m checkpoint.final_report validate`, then `capacity --aum …`, `seed` and `summarize` (full list in FINAL.md) | [FINAL.md](checkpoint/FINAL.md), [final/](checkpoint/final) |
| Charts | `pip install matplotlib`, then `python -m checkpoint.charts` | [final/charts/](checkpoint/final/charts) |
| Same run as the sealed test | `python run_practice.py --strategy strategy.py` | `practice_results.csv` |
| Tests | `python -m unittest discover -s tests` | |

## Research data pipeline

Run `python3 -m research_data` from the repository root to export the point-in-time development panel. The [feature guide](research_data/README.md) covers the Python API, timing, units, quality flags and validation command.

## Local data terminal

The read-only terminal provides company charts, comparisons, all source records with CSV export, and data-quality views. It reads this repository's existing `data/` directory automatically.

Requires Node.js 20.19+ (or 22.12+) and Python 3.10+. From the repository root:

```bash
cd terminal
npm ci
npm start
```

Open **http://127.0.0.1:8765**. For frontend development, use `npm run dev` and open `http://127.0.0.1:5173` instead. Stop the running server before switching modes.

F1–F5 switch views. The command bar accepts those same commands and company commands such as `C0812 FA`. See [terminal/README.md](terminal/README.md) for the full guide and test commands.

## The data is simulated

The companies, prices and accounts are generated by a model built to behave like the US large-cap market from 1998 to 2025: crises, sector booms and busts, index changes, takeovers, bankruptcies, earnings seasons and analyst forecasts. Annual market returns roughly follow history, but individual months and sector paths are synthetic, and no company corresponds to a real one. Some characteristics in the data genuinely predict returns, some used to and stopped, and most never did.

You receive January 1998 to December 2020. The years 2021 to 2025 are sealed. Data starts in 1998 so that a risk model or a signal needing several years of history can be estimated before a backtest that starts in 2001.

## Files

All money amounts are in **$ millions** unless stated. All dates are month-ends except `report_date` and `fiscal_period_end`.

| File | One row per | Columns |
| --- | --- | --- |
| `returns.csv` | company, month | `ret` total return over the month (dividends included); `delist_flag` 1 in a company's final month; `delist_reason` failure, acquired or other |
| `market_cap.csv` | company, month | `market_cap` at the END of the month |
| `benchmark.csv` | month, member | `weight` of each of the 500 members at the END of the month (weights add up to 1) |
| `benchmark_returns.csv` | month | `bench_ret` the benchmark's return over the month |
| `sectors.csv` | company | `sector` (11 sectors) and `ipo_date`, the first month-end the company exists |
| `fundamentals.csv` | company, quarter | `fiscal_period_end`, `report_date`, `book_equity`, `earnings`, `sales`, `total_assets`, `operating_cash_flow` |
| `estimates.csv` | company, month | `earnings_forecast_12m` consensus forecast of earnings over the next 12 months; `n_analysts` |
| `alt_data.csv` | company, month | `web_traffic_index` (positive, unitless) |
| `liquidity.csv` | company, month | `adv_usd_m` average daily dollar trading volume |
| `risk_free.csv` | month | `rf` risk-free return over the month (a monthly rate, not annual) |

## Conventions that matter

**Timing.** The return in row (company, month t) is earned over month t, from the end of month t-1 to the end of month t. Market caps and benchmark weights are at the end of month t. So weights decided at the end of month t earn the returns of month t+1, which is how the engine runs your strategy.

**Benchmark.** The benchmark return for month t is the end-of-(t-1) weights times the month-t returns, delisting returns included. You can reproduce it exactly from the files. Your portfolio may hold only companies that are benchmark members on the rebalance date; the other companies are there for research.

**Fundamentals become known on `report_date`, not `fiscal_period_end`.** Figures for a quarter are published weeks after it ends. A row is usable at month-end t only if its `report_date` is on or before t. Using `fiscal_period_end` instead lets information from the future into your signals, and the results will look far better than anything achievable. The engine applies the `report_date` rule for you inside `build_portfolio`, but your research code must apply it too.

**Fundamentals are quarterly flows.** `earnings`, `sales` and `operating_cash_flow` are for the quarter alone; add the latest four published quarters for a trailing twelve-month figure. `book_equity` and `total_assets` are balance-sheet levels at the quarter's end.

**Forecasts.** `earnings_forecast_12m` is a rolling 12-month consensus in $ millions (not per share). It is missing when `n_analysts` is 0.

**Alternative data.** Web traffic exists only for some companies and only from 2012; coverage grows over time. Missing means not covered.

**New listings.** A company appears in `sectors.csv` and `market_cap.csv` at its `ipo_date`; its first return is for the following month. New listings join the benchmark only after several months, so some members have short histories: your signals need a rule for missing values.

**Delistings.** A company that leaves the data does so in the month with `delist_flag` 1, and that month's `ret` includes the delisting return: large losses for failures, the takeover price for acquisitions. Nothing follows. Leaving delisted companies out of a backtest makes it look better than reality.

**Data errors.** As in real vendor data, a small number of fundamentals values are missing or wrong (for example a value recorded in the wrong units, or with the wrong sign). Returns, market caps and benchmark data are clean.

## Trading costs

`data/cost_model.py` gives the one-way cost of a trade in basis points:

```python
from cost_model import one_way_cost_bp
bp = one_way_cost_bp(trade_usd, adv_usd_m, daily_vol, mcap_usd_m, year)
cost_in_dollars = abs(trade_usd) * bp / 1e4
```

`trade_usd` is in dollars; `adv_usd_m` and `mcap_usd_m` are in $ millions, as in the files; `daily_vol` is a decimal. The cost is half the bid-ask spread (smaller for larger companies, wider in the early 2000s) plus market impact that grows with the square root of the trade's size relative to daily volume. The engine estimates `daily_vol` as the standard deviation of the trailing 12 monthly returns divided by the square root of 21 (`fp_engine.daily_vol_panel`); use the same estimate if you build costs into your optimiser.

## Your strategy file

Your submission must include `strategy.py` with:

```python
def build_portfolio(data, date, current_weights):
    # data            : dict of DataFrames, one per CSV, keys as the file names without .csv,
    #                   cut off at `date` (fundamentals by report_date)
    # date            : the month-end being rebalanced (pandas Timestamp)
    # current_weights : pandas Series of the weights held going into `date`, after price drift
    #                   (may add up to slightly less than 1 after a delisting; the rest is cash)
    # return          : pandas Series of weights indexed by company_id
    ...
```

Rules the engine enforces: weights non-negative, adding up to 1 (within 1e-6), benchmark members at `date` only. If your strategy reads its own files (saved parameters, a fitted model), open them with paths relative to `strategy.py`:
`os.path.join(os.path.dirname(os.path.abspath(__file__)), "params.json")`. Sixty months must run in under 10 minutes.

## Running a backtest

```
python run_practice.py --strategy path/to/strategy.py
python run_practice.py --strategy path/to/strategy.py --start 2010-12-31 --end 2020-11-30 --aum 10e9
```

`--start` and `--end` are rebalance dates; the defaults give returns for January 2001 to December 2020. The runner prints active return before and after costs, tracking error, information ratio, turnover, active share and the worst drawdown against the benchmark, and writes one row per month to `practice_results.csv` next to your strategy. The fund starts as a copy of the benchmark, on a $1bn fund unless `--aum` says otherwise.

The sealed test runs the same engine from the end of 2020 to the end of 2025, with the same rules. The practice runner's numbers on 2001-2020 are an in-sample result for any strategy developed on those years; your forecast of the sealed period should say how much of it you expect to survive.
