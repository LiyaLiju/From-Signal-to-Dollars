# News Travels Slowly: From Signal to Dollars

**CS 4973 Quantitative Finance, Fall 2026, Group 1:** Arjun Sikka, Aryan Sinha, Benji Alwis, Liya Liju, Neel Mallik, Noel Burra

A long-only US equity strategy for a $1bn fund, measured against the course benchmark at about 5% tracking error and rebalanced monthly with point-in-time data.
- **Signals:** three, which passed a registered t > 3 test on 2001–2014: low asset growth, high cash-flow yield and high forward earnings yield.
- **Portfolio:** built by an optimizer with a risk model and trading costs.

**The honest result:**
- The strategy beat the benchmark by **4.4% a year after costs** on the years it was built on (2001–2014).
- It **trailed by 1.9% a year** on the held-back years (2015–2020).
- Its risk control held in both periods.

## Results ($1bn fund, after trading costs)

| | Development 2001–2014 | Validation 2015–2020 |
|---|---:|---:|
| Active return vs benchmark (t-stat) | **+4.36%** (3.45) | **−1.92%** (−1.00) |
| Dollars a year | +$43.6m | −$19.2m |
| Before costs / trading costs | 4.90% / 0.54% | −1.53% / 0.39% |
| Predicted / realized tracking error | 4.43% / 4.73% | 4.45% / 4.68% |
| Information ratio | 0.92 | −0.41 |
| Turnover / active share | 97% / 75% | 91% / 82% |
| Worst drawdown vs benchmark | −14.0% | −15.6% |
| Fund / benchmark return per year | 11.4% / 7.1% | 11.7% / 13.6% |
| Net portfolio Sharpe | 0.617 | 0.689 |

<table>
<tr><td><img src="checkpoint/final/charts/cumulative_active.png" alt="Cumulative net active return"></td><td><img src="checkpoint/final/charts/road_to_dollars.png" alt="Road from paper return to dollars"></td></tr>
<tr><td><img src="checkpoint/final/charts/signal_validation.png" alt="Signals in research vs validation"></td><td><img src="checkpoint/final/charts/tracking_error.png" alt="Predicted vs realized tracking error"></td></tr>
<tr><td><img src="checkpoint/final/charts/attribution.png" alt="Return attribution"></td><td><img src="checkpoint/final/charts/capacity.png" alt="Capacity"></td></tr>
</table>

## The six stages

| Stage | What we did | Key number |
|---|---|---|
| 1. Research | 14 registered signals plus 15 strategy variations, all logged (29 tries) | 3 signals passed t > 3; all 3 faded in 2015–2020 |
| 2. Alpha | Percentile ranks, equal weights, `α = 0.03 × specific volatility × score` | Transfer coefficient 0.52 |
| 3. Risk | 5-factor statistical model on 36 months, scaled by its recent forecast misses | Predicted 4.4% vs realized 4.7% |
| 4. Portfolio | Clarabel optimizer: 4.5% predicted-TE ceiling, ±2% per stock, ±5% per sector, trades ≤ 20% of daily volume | Active share 75% |
| 5. Backtest | Monthly, point-in-time, delistings kept, supplied cost model, independently audited | +4.36% a year after costs (2001–14) |
| 6. Attribution & dollars | Factor attribution, road from paper to dollars, capacity | 3.5% a year was selection beyond factors; capacity about $5bn |

**Sealed-test forecast, 2021–2025:**
- **Active return after costs:** about **−0.5% a year**, 90% range −4.5% to +3.5%.
- **Tracking error:** about **4.5%**, 90% range 3.7%–5.4%.

The reasoning is in [checkpoint/FINAL.md](checkpoint/FINAL.md).

## Reproduce every number

Install with `pip install -r requirements.txt`. The engine needs only numpy and pandas, but **`strategy.py` also needs scipy and the Clarabel solver**. [checkpoint_risk/requirements.txt](checkpoint_risk/requirements.txt) pins the exact versions behind every reported number. Run everything from the repository root.

| What | Command | Results |
|---|---|---|
| Signal research (14 signals, 2001–2014) | `python -m signal_research` | [REPORT.md](signal_research/results/REPORT.md), [trials.csv](signal_research/trials.csv) |
| Each selected signal, 2015–2020 | `python -m signal_research.validation` | [results/validation/](signal_research/results/validation) |
| Strategy variations tried (15) | logged | [strategy_trials.csv](signal_research/strategy_trials.csv) |
| $1bn development backtest, audited | `python -m checkpoint.backtest` | [checkpoint/README.md](checkpoint/README.md), [results/](checkpoint/results) |
| Return attribution | `python -m checkpoint.attribution` | [ATTRIBUTION.md](checkpoint/ATTRIBUTION.md) |
| Validation, road to dollars, capacity, forecast | `python -m checkpoint.final_report validate`, `capacity --aum …`, `seed`, `summarize` | [FINAL.md](checkpoint/FINAL.md), [final/](checkpoint/final) |
| Charts | `pip install matplotlib`, then `python -m checkpoint.charts` | [final/charts/](checkpoint/final/charts) |
| Same run as the sealed test | `python run_practice.py --strategy strategy.py` | `practice_results.csv` |
| Tests (49) | `python -m unittest discover -s tests` | |

## Repository map

| Path | Contents |
|---|---|
| [strategy.py](strategy.py) | The submitted `build_portfolio` |
| [BACKGROUND.md](BACKGROUND.md) | Key concepts, related papers and data sources |
| [checkpoint_alpha.py](checkpoint_alpha.py) | Signals → scores → expected active returns |
| [checkpoint_risk/](checkpoint_risk) | Risk model, its calibration and the optimizer ([METHODS.md](checkpoint_risk/METHODS.md)) |
| [checkpoint/](checkpoint) | Audited backtest, attribution, final report and charts |
| [signal_research/](signal_research) | Registered signal tests, trial logs and validation |
| [research_data/](research_data) | Point-in-time feature pipeline (`python -m research_data`) |
| [terminal/](terminal) | Local data terminal for exploring the dataset ([guide](terminal/README.md)) |
| [tests/](tests) | Unit, timing and end-to-end tests |

## Contributions

<!-- Each member edits only their own section below. On GitHub: open README.md, click the pencil (Edit) icon,
     replace "To be added." under your name with a short paragraph or bullet list, then click "Commit changes".
     The edit appears on the repository's front page straight away. -->

One section per member, written by that member.

### Arjun Sikka
- **Before the checkpoint:**
  - evaluated the **14 registered proposal signals** across **168 monthly holding periods** (January 2001 through December 2014), using **point-in-time data** and the **prespecified research protocol**;
  - identified **asset growth**, **cash-flow yield** and **forward earnings yield** as the three signals that passed the **spread t > 3** criterion;
  - built the **monthly checkpoint alpha** combining those three signals, and added the research results, methodology documentation, and tests for **data timing**, **outcome alignment** and **signal evaluation**.
- **Final stage:** helped edit and refine the **presentation slides** to make the research process and findings clear.
- **Pull requests and commits:** authored #8, reviewed #4 and #5
- **Tools:** used AI coding tools, as the course rules allow, and can explain every result here.

### Aryan Sinha
- **Before the checkpoint:** wrote the group proposal and built the local data terminal. Built the point-in-time research pipeline and the registered test of the 14 proposal signals, which selected the three that passed t > 3. Built the checkpoint alpha model, the risk model and optimizer, and the audited $1bn backtest for the November 30 checkpoint.
- **Final stage:**
  - found and fixed an accounting unit error (assets recorded 1000× too small);
  - made `strategy.py` load from any folder for the sealed test;
  - tested and adopted percentile ranks, specific-volatility sizing and the risk-model correction, including the seed that starts the sealed run corrected;
  - logged all 29 tries and ran the 2015–2020 validation for the strategy and for each signal;
  - built the return attribution, the road to dollars, the capacity study, the sealed-test forecast, the charts and this README.
- **Pull requests:** opened #10–#20, all now on `main`.
- **Tools:** used AI coding tools, as the course rules allow, and can explain every result here.

### Benji Alwis
- **Before the checkpoint:** Generated potential proposals with Aryan and others before selecting one of Aryan's proposals. Did extra research to help with the alpha model and risk model.
- **Final stage:**
- - **Sources:** Worked with Neel on collecting and citing the research sources.
- - **Slides:** Created the initial and final slides and talking points for the presentation before checks were done by the team.
  - Made sure the slides cross referenced the right data and made sure that any inaccuracies and hallucinations in citing were caught and flagged before reviewing with the team and fixing.
  - **Repo**
  - verified the final code from a clean install, the way the sealed test runs it: all 49 tests pass, and 60 months run in about 76 seconds;
- **Pull requests:** Helped Arjun with review #4 and did checks to make sure there were no conflicts. Built extra redundant checks to verify and debug before removing on my end. Did value and label checks against the repository and flagged corrections before Neel checked for the final time.
- - **Tools:** Used AI coding tools, as the course rules allow, and can explain every result here.

### Liya Liju
- **Group lead:** led and coordinated the group throughout the project:
  - scheduled meetings and set internal deadlines for each milestone;
  - split up the work and assigned tasks to each member;
  - kept the team on track for the proposal, the November 30 checkpoint and the final submission.
- **Before the checkpoint:**
  - set up the group repository with the course data, backtest engine and practice runner;
  - reviewed and merged the portfolio construction and $1bn backtest pull requests (#4, #5);
  - found and fixed a solver issue that inflated the reported holdings count from 78 to 192;
  - pinned the package versions after finding that pandas 3 broke the research-data tests on a clean install.
- **Final stage:**
  - made the strategy robust for the sealed test: missing market caps and volumes are filled with the month's median, and if a month still fails, the strategy holds a safe portfolio instead of crashing the whole 60-month run;
  - mapped the remaining work against the grading rubric and organized the final push, assigning slide sections and the presentation notes;
  - did the final review of the slide deck, making sure every number on the slides is reported correctly and reproduced by the code;
  - verified the final code from a clean install, the way the sealed test runs it: all 49 tests pass, and 60 months run in about 76 seconds;
- **Pull requests and commits:** merged #4 and #5
- **Tools:** used AI coding tools, as the course rules allow, and can explain every result here.
  
### Neel Mallik
- **Data checks:** cross-verified the results reported on the slides against the code's outputs.
  - Specifically: signal research, validation, backtest, attribution, capacity and forecast files. 
- **Sources:** worked with Benji on collecting and citing the research sources.
- **Slides:** helped make sure the slides were readable and properly formatted prior to any data collection and display.
- **Final review:** Did the final slide-by-slide pass, checking each value and label against the repository and flagging corrections before submission (looking most closely at visual representations, like graphs).
- **Tools:** used AI tools, as the course rules allow, as a second check to make sure nothing slipped past me, and can explain every result on the slides.

### Noel Burra
- **Before the checkpoint:** reviewed the portfolio construction and backtesting implementations, evaluated portfolio constraints, and integrated checkpoint code and documentation into `main`.
- **Final stage:**
  - conducted sensitivity analysis of the portfolio optimizer by implementing and backtesting alternative tracking error ceilings of 4% and 4.5% against the original 5% configuration;
  - evaluated the impact of alternative risk budgets on realized tracking error, active returns, diversification, trading costs and information ratios to inform the final risk calibration decision;
  - developed an alternative factor attribution prototype and reviewed the final attribution methodology and results;
  - analyzed backtest and validation performance and updated the performance, annual active return and attribution slides.
- **Pull requests:** reviewed #4, #5 and #7, consolidated checkpoint changes into `main`, and maintained the `risk-calibration` branch for optimizer testing.
- **Tools:** used AI coding tools, as the course rules allow, to assist with implementation, testing and quantitative analysis.

## References

Harvard style, in alphabetical order. These papers give background for our signals and methods and were compiled after the research was finished. [BACKGROUND.md](BACKGROUND.md) cites each one next to the idea it relates to.

- Ang, A., Hodrick, R.J., Xing, Y. and Zhang, X. (2006) ‘The cross-section of volatility and expected returns’, *The Journal of Finance*, 61(1), pp. 259–299. Available at: <https://doi.org/10.1111/j.1540-6261.2006.00836.x>.
- Armstrong, C.S., Konchitchki, Y. and Zhang, B. (2025) ‘Digital traffic, financial performance, and stock valuation’, *The Accounting Review*, 100(6), pp. 29–60. Available at: <https://doi.org/10.2308/tar-2023-0133>.
- Basu, S. (1977) ‘Investment performance of common stocks in relation to their price-earnings ratios: a test of the efficient market hypothesis’, *The Journal of Finance*, 32(3), pp. 663–682. Available at: <https://doi.org/10.1111/j.1540-6261.1977.tb01979.x>.
- Bernard, V.L. and Thomas, J.K. (1989) ‘Post-earnings-announcement drift: delayed price response or risk premium?’, *Journal of Accounting Research*, 27, pp. 1–36. Available at: <https://doi.org/10.2307/2491062>.
- Blitz, D., Huij, J. and Martens, M. (2011) ‘Residual momentum’, *Journal of Empirical Finance*, 18(3), pp. 506–521. Available at: <https://doi.org/10.1016/j.jempfin.2011.01.003>.
- Campbell, J.Y., Hilscher, J. and Szilagyi, J. (2008) ‘In search of distress risk’, *The Journal of Finance*, 63(6), pp. 2899–2939. Available at: <https://doi.org/10.1111/j.1540-6261.2008.01416.x>.
- Carhart, M.M. (1997) ‘On persistence in mutual fund performance’, *The Journal of Finance*, 52(1), pp. 57–82. Available at: <https://doi.org/10.1111/j.1540-6261.1997.tb03808.x>.
- Chan, L.K.C., Jegadeesh, N. and Lakonishok, J. (1996) ‘Momentum strategies’, *The Journal of Finance*, 51(5), pp. 1681–1713. Available at: <https://doi.org/10.1111/j.1540-6261.1996.tb05222.x>.
- Clarke, R., de Silva, H. and Thorley, S. (2002) ‘Portfolio constraints and the fundamental law of active management’, *Financial Analysts Journal*, 58(5), pp. 48–66. Available at: <https://doi.org/10.2469/faj.v58.n5.2468>.
- Connor, G. and Korajczyk, R.A. (1988) ‘Risk and return in an equilibrium APT: application of a new test methodology’, *Journal of Financial Economics*, 21(2), pp. 255–289. Available at: <https://doi.org/10.1016/0304-405X(88)90062-1>.
- Cooper, M.J., Gulen, H. and Schill, M.J. (2008) ‘Asset growth and the cross-section of stock returns’, *The Journal of Finance*, 63(4), pp. 1609–1651. Available at: <https://doi.org/10.1111/j.1540-6261.2008.01370.x>.
- Elgers, P.T., Lo, M.H. and Pfeiffer, R.J. (2001) ‘Delayed security price adjustments to financial analysts’ forecasts of annual earnings’, *The Accounting Review*, 76(4), pp. 613–632. Available at: <https://doi.org/10.2308/accr.2001.76.4.613>.
- Fama, E.F. and French, K.R. (1992) ‘The cross-section of expected stock returns’, *The Journal of Finance*, 47(2), pp. 427–465. Available at: <https://doi.org/10.1111/j.1540-6261.1992.tb04398.x>.
- Grinold, R.C. (1994) ‘Alpha is volatility times IC times score’, *The Journal of Portfolio Management*, 20(4), pp. 9–16. Available at: <https://doi.org/10.3905/jpm.1994.409482>.
- Harvey, C.R., Liu, Y. and Zhu, H. (2016) ‘… and the cross-section of expected returns’, *The Review of Financial Studies*, 29(1), pp. 5–68. Available at: <https://doi.org/10.1093/rfs/hhv059>.
- Jegadeesh, N. (1990) ‘Evidence of predictable behavior of security returns’, *The Journal of Finance*, 45(3), pp. 881–898. Available at: <https://doi.org/10.1111/j.1540-6261.1990.tb05110.x>.
- Jegadeesh, N. and Titman, S. (1993) ‘Returns to buying winners and selling losers: implications for stock market efficiency’, *The Journal of Finance*, 48(1), pp. 65–91. Available at: <https://doi.org/10.1111/j.1540-6261.1993.tb04702.x>.
- Lakonishok, J., Shleifer, A. and Vishny, R.W. (1994) ‘Contrarian investment, extrapolation, and risk’, *The Journal of Finance*, 49(5), pp. 1541–1578. Available at: <https://doi.org/10.1111/j.1540-6261.1994.tb04772.x>.
- Lee, C.M.C. and So, E.C. (2017) ‘Uncovering expected returns: information in analyst coverage proxies’, *Journal of Financial Economics*, 124(2), pp. 331–348. Available at: <https://doi.org/10.1016/j.jfineco.2017.01.007>.
- McLean, R.D. and Pontiff, J. (2016) ‘Does academic research destroy stock return predictability?’, *The Journal of Finance*, 71(1), pp. 5–32. Available at: <https://doi.org/10.1111/jofi.12365>.
- Newey, W.K. and West, K.D. (1987) ‘A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix’, *Econometrica*, 55(3), pp. 703–708. Available at: <https://doi.org/10.2307/1913610>.
- Sloan, R.G. (1996) ‘Do stock prices fully reflect information in accruals and cash flows about future earnings?’, *The Accounting Review*, 71(3), pp. 289–315. Available at: <https://doi.org/10.2308/tar-9608042309>.

## Course data and engine

The sections below are the course pack's documentation of the dataset, engine and rules.

### The data is simulated

The companies, prices and accounts are generated by a model built to behave like the US large-cap market from 1998 to 2025: crises, sector booms and busts, index changes, takeovers, bankruptcies, earnings seasons and analyst forecasts. Annual market returns roughly follow history, but individual months and sector paths are synthetic, and no company corresponds to a real one. Some characteristics in the data genuinely predict returns, some used to and stopped, and most never did.

You receive January 1998 to December 2020. The years 2021 to 2025 are sealed. Data starts in 1998 so that a risk model or a signal needing several years of history can be estimated before a backtest that starts in 2001.

### Files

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

### Conventions that matter

**Timing.** The return in row (company, month t) is earned over month t, from the end of month t-1 to the end of month t. Market caps and benchmark weights are at the end of month t. So weights decided at the end of month t earn the returns of month t+1, which is how the engine runs your strategy.

**Benchmark.** The benchmark return for month t is the end-of-(t-1) weights times the month-t returns, delisting returns included. You can reproduce it exactly from the files. Your portfolio may hold only companies that are benchmark members on the rebalance date; the other companies are there for research.

**Fundamentals become known on `report_date`, not `fiscal_period_end`.** Figures for a quarter are published weeks after it ends. A row is usable at month-end t only if its `report_date` is on or before t. Using `fiscal_period_end` instead lets information from the future into your signals, and the results will look far better than anything achievable. The engine applies the `report_date` rule for you inside `build_portfolio`, but your research code must apply it too.

**Fundamentals are quarterly flows.** `earnings`, `sales` and `operating_cash_flow` are for the quarter alone; add the latest four published quarters for a trailing twelve-month figure. `book_equity` and `total_assets` are balance-sheet levels at the quarter's end.

**Forecasts.** `earnings_forecast_12m` is a rolling 12-month consensus in $ millions (not per share). It is missing when `n_analysts` is 0.

**Alternative data.** Web traffic exists only for some companies and only from 2012; coverage grows over time. Missing means not covered.

**New listings.** A company appears in `sectors.csv` and `market_cap.csv` at its `ipo_date`; its first return is for the following month. New listings join the benchmark only after several months, so some members have short histories: your signals need a rule for missing values.

**Delistings.** A company that leaves the data does so in the month with `delist_flag` 1, and that month's `ret` includes the delisting return: large losses for failures, the takeover price for acquisitions. Nothing follows. Leaving delisted companies out of a backtest makes it look better than reality.

**Data errors.** As in real vendor data, a small number of fundamentals values are missing or wrong (for example a value recorded in the wrong units, or with the wrong sign). Returns, market caps and benchmark data are clean.

### Trading costs

`data/cost_model.py` gives the one-way cost of a trade in basis points:

```python
from cost_model import one_way_cost_bp
bp = one_way_cost_bp(trade_usd, adv_usd_m, daily_vol, mcap_usd_m, year)
cost_in_dollars = abs(trade_usd) * bp / 1e4
```

`trade_usd` is in dollars; `adv_usd_m` and `mcap_usd_m` are in $ millions, as in the files; `daily_vol` is a decimal. The cost is half the bid-ask spread (smaller for larger companies, wider in the early 2000s) plus market impact that grows with the square root of the trade's size relative to daily volume. The engine estimates `daily_vol` as the standard deviation of the trailing 12 monthly returns divided by the square root of 21 (`fp_engine.daily_vol_panel`); use the same estimate if you build costs into your optimiser.

### Your strategy file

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

### Running a backtest

```
python run_practice.py --strategy path/to/strategy.py
python run_practice.py --strategy path/to/strategy.py --start 2010-12-31 --end 2020-11-30 --aum 10e9
```

`--start` and `--end` are rebalance dates; the defaults give returns for January 2001 to December 2020. The runner prints active return before and after costs, tracking error, information ratio, turnover, active share and the worst drawdown against the benchmark, and writes one row per month to `practice_results.csv` next to your strategy. The fund starts as a copy of the benchmark, on a $1bn fund unless `--aum` says otherwise.

The sealed test runs the same engine from the end of 2020 to the end of 2025, with the same rules. The practice runner's numbers on 2001-2020 are an in-sample result for any strategy developed on those years; your forecast of the sealed period should say how much of it you expect to survive.
