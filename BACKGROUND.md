# Background: concepts, literature and data sources

This page explains the ideas behind the project and where they come from. The papers give context for each idea. They were compiled after the research was finished, and our measures often differ from theirs. All project results come from the course's simulated data.

## Key concepts

| Term | Meaning |
|---|---|
| Signal | A number known today that may help predict which stocks do better next month |
| Point-in-time | Using only what was public on the decision date. Accounts count from `report_date`, not the quarter's end |
| Spread | Average next-month return of the top 20% of stocks on a signal, minus the bottom 20% |
| Information coefficient (IC) | Correlation between a signal and the returns that follow. We use rank correlation when testing signals |
| t-statistic | An estimate divided by its standard error. Larger values are harder to explain by luck |
| Alpha | Expected return relative to the benchmark |
| Active return | Fund return minus benchmark return |
| Tracking error | Annualized volatility of active return |
| Information ratio | Annual active return divided by tracking error |
| Transfer coefficient | How closely the portfolio's active weights match what the forecasts would ask for without constraints |

## The 14 signals

Exact formulas are in [research_data/README.md](research_data/README.md) and [trials.csv](signal_research/trials.csv). "Passed" means a spread t-statistic above 3 on 2001–2014. All three passing signals turned negative in 2015–2020, though not significantly ([FINAL.md](checkpoint/FINAL.md)).

| Signal | Idea | Related paper | Passed |
|---|---|---|:---:|
| Low asset growth | Companies that expand fast tend to earn lower returns later | (Cooper, Gulen and Schill, 2008) | **Yes** |
| Cash-flow yield | Stocks that are cheap relative to cash flow tend to do better | (Lakonishok, Shleifer and Vishny, 1994) | **Yes** |
| Forward earnings yield | Stocks that are cheap relative to expected earnings tend to do better | (Basu, 1977; Elgers, Lo and Pfeiffer, 2001) | **Yes** |
| Forecast revisions | Prices and analysts respond gradually to earnings news | (Chan, Jegadeesh and Lakonishok, 1996) | No |
| Analyst coverage change | Unusually high coverage can signal better future returns | (Lee and So, 2017) | No |
| Web-traffic growth | Web traffic carries news about future performance that prices don't fully reflect | (Armstrong, Konchitchki and Zhang, 2025) | No |
| Seasonal earnings change | Prices keep drifting after earnings news | (Bernard and Thomas, 1989) | No |
| Book-to-market | Stocks that are cheap relative to book equity tend to do better | (Fama and French, 1992) | No |
| Low accruals | Earnings backed by cash last longer than accrual earnings | (Sloan, 1996) | No |
| 12–1 momentum | Past winners tend to keep winning over 3 to 12 months | (Jegadeesh and Titman, 1993) | No |
| One-month reversal | Last month's return tends to partly reverse | (Jegadeesh, 1990) | No |
| Low volatility | Highly volatile stocks have earned low returns | (Ang *et al.*, 2006) | No |
| Residual momentum | Momentum in the part of returns that common factors don't explain | (Blitz, Huij and Martens, 2011) | No |
| Failure safety | Stocks with a high failure probability have earned low returns | (Campbell, Hilscher and Szilagyi, 2008) | No |

Main places where our measure differs from the paper's:

- **Basu (1977)** uses reported earnings; we use analyst forecasts. **Elgers, Lo and Pfeiffer (2001)** study returns after analysts' annual forecasts.
- **Lee and So (2017)** study coverage relative to what a firm's size, trading volume and past returns predict. We use the one-month change in the raw number of analysts, so the link is loose.
- **Ang *et al.* (2006)** focus on volatility left over after common factors, but also sort on total volatility. They mainly use one month of daily returns; we use total volatility over 12 monthly returns.
- **Blitz, Huij and Martens (2011)** remove the Fama–French factors; we remove three principal components.
- **Campbell, Hilscher and Szilagyi (2008)** predict failure from accounting and market variables; we use only size, six-month return and six-month volatility.

## Methods

| Method | How we use it | Related paper |
|---|---|---|
| t > 3 hurdle | Testing many signals makes lucky results likely, so the bar is higher than the usual 2 | (Harvey, Liu and Zhu, 2016) |
| Newey–West standard errors | Allow for months that are correlated with each other | (Newey and West, 1987) |
| Out-of-sample decay | Published predictors tend to weaken outside their original sample. We held back 2015–2020 to check for this kind of fading | (McLean and Pontiff, 2016) |
| Alpha = volatility × IC × score | Turns a score into an expected return; we assume an IC of 0.03 and use stock-specific volatility | (Grinold, 1994) |
| Transfer coefficient | Measures how much of the forecast survives the portfolio limits | (Clarke, de Silva and Thorley, 2002) |
| Principal-components risk model | Estimates common risk factors from returns when there are more stocks than months | (Connor and Korajczyk, 1988) |
| Market, size, value and momentum attribution | Separates factor tilts from stock selection; our factors are built from the course universe | (Carhart, 1997) |

Details are in [PROTOCOL.md](signal_research/PROTOCOL.md), [METHODS.md](checkpoint_risk/METHODS.md) and [ATTRIBUTION.md](checkpoint/ATTRIBUTION.md).

## Data sources

All ten CSV files and the cost model come from the CS 4973 final project course pack. The data is **simulated**: no company corresponds to a real one, and no outside market data is used. The released period is January 1998 to December 2020, and `fundamentals.csv` also includes earlier reports, from February 1996. `market_cap.csv` and `benchmark.csv` include the December 1997 starting values. Column definitions are in the [README](README.md#files).

| File | Rows | Used for |
|---|---:|---|
| [returns.csv](data/returns.csv) | 190,901 | Momentum, reversal, volatility, failure model, risk model, backtest, attribution |
| [market_cap.csv](data/market_cap.csv) | 192,027 | Yields and other ratios, company size, trading costs |
| [fundamentals.csv](data/fundamentals.csv) | 68,228 | Asset growth, cash-flow yield, book-to-market, accruals, earnings change |
| [estimates.csv](data/estimates.csv) | 190,901 | Forward earnings yield, forecast revisions, analyst coverage |
| [alt_data.csv](data/alt_data.csv) | 31,682 | Web-traffic growth (from 2012, partial coverage) |
| [benchmark.csv](data/benchmark.csv) | 138,500 | Investable universe and benchmark weights |
| [benchmark_returns.csv](data/benchmark_returns.csv) | 276 | Active return, market factor, attribution betas, risk-model calibration |
| [sectors.csv](data/sectors.csv) | 1,126 | Sector limits, attribution, risk estimates for stocks with short histories |
| [liquidity.csv](data/liquidity.csv) | 190,901 | Trade-size limits and trading costs |
| [risk_free.csv](data/risk_free.csv) | 276 | Sharpe ratio and market factor |
| [cost_model.py](data/cost_model.py) | – | Trading costs |

[FINAL.md](checkpoint/FINAL.md) also cites a course guest lecture on how much of a paper return reaches a fund.

## References

The full Harvard-style reference list is in the [README](README.md#references).
