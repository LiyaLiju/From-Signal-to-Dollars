# Where the active return came from

This attribution answers the question left open in the November 30 briefing: did the strategy's 2001–2014 outperformance come from tilts toward market, size, value, momentum and sectors, or from something beyond them? The method was fixed before the first run and is documented in [attribution.py](attribution.py). Run it with `python -m checkpoint.attribution`. By default it reads the saved backtest in [results/](results) and writes [results/attribution/](results/attribution). The saved output is for the final strategy, the "Latest, 4.5%" column below. The 2015–2020 validation is reported in [FINAL.md](FINAL.md).

## Method in brief

**Holdings-based (exact).** At each decision, every benchmark member gets four characteristics:

- **beta:** 36-month slope on the benchmark
- **size:** log market cap
- **value:** book-to-market
- **momentum:** 12-1 month return

Each is converted to a standardized percentile rank. A weighted cross-sectional regression of the next month's returns on those ranks and on sector indicators then gives each month's sector and style returns. The portfolio's active weights split its gross active return exactly into:

- **sectors**
- **the four styles**
- **selection:** stock returns those factors don't explain

**Returns-based check.** Monthly net active return is regressed on four long-short portfolios built from the same members, with Newey-West t-statistics (4 lags):

- market minus risk-free
- small minus big
- cheap minus expensive (book-to-market)
- winners minus losers

The factors are built from this course's 500-stock universe, not taken from external factor libraries.

## Results, January 2001 – December 2014 (development sample)

**Annual contributions to active return.** The three columns are:

- **November 30 run:** the saved run on `main`, 5% ceiling.
- **Latest strategy:** PRs #10–#17 combined, at a 4.5% and a 5% ceiling.

| Source | Nov 30 run | Latest, 4.5% | Latest, 5% |
|---|---:|---:|---:|
| Sectors | 0.62% | 0.56% | 0.61% |
| Market beta | −0.27% | −0.00% | −0.05% |
| Size (small tilt) | 0.91% | 0.80% | 0.83% |
| Value (cheap tilt) | 0.55% | 0.32% | 0.31% |
| Momentum (loser tilt) | 0.01% | −0.25% | −0.24% |
| **Selection beyond these factors** | **3.14%** (t 2.6) | **3.48%** (t 3.7) | **3.64%** (t 3.4) |
| = Gross active return | 4.96% | 4.90% | 5.09% |
| Trading cost | −0.69% | −0.54% | −0.57% |
| = Net active return | 4.27% | 4.36% | 4.52% |

**Average active tilts** (portfolio minus benchmark, in cross-sectional standard deviations of rank):

| | Nov 30 run | Latest, 4.5% |
|---|---:|---:|
| Beta | +0.14 | +0.01 |
| Size | −1.13 | −0.84 |
| Value | +1.21 | +0.96 |
| Momentum | −0.43 | −0.33 |

**Share of active risk (variance), latest at 4.5%:**

| Source | Share |
|---|---:|
| Selection | 65% |
| Value | 42% |
| Sectors | 3% |
| Beta | 1% |
| Size | −1% |
| Momentum | −9% |

The shares add to 100%. Negative shares offset other sources.

**Returns-based check (net active return):**

| | Nov 30 run | Latest, 4.5% |
|---|---:|---:|
| Alpha per year | 2.88% (t 2.2) | 3.07% (t 3.0) |
| Small-minus-big loading | 0.29 (t 4.4) | 0.23 (t 3.2) |
| Cheap-minus-expensive loading | 0.27 (t 5.6) | 0.25 (t 5.6) |
| Market / momentum loadings | not significant | not significant |
| R² | 25% | 27% |

**By sub-period, latest at 4.5%:**

| | 2001–2007 | 2008–2014 |
|---|---:|---:|
| Gross active return | 6.83% | 2.97% |
| from value | +2.23% | −1.60% |
| from size | +0.61% | +0.99% |
| from selection | +4.66% (t 5.0) | +2.29% (t 1.4) |

## What this means

1. **About 70% of the gross outperformance is selection beyond known factors.**
   - After removing sector, beta, size, value and momentum effects, about 3.5% a year remains (t ≈ 3.7). The returns-based check agrees: about 3% a year of alpha.
   - This is the part the three signals (cash-flow yield, forward earnings yield, low asset growth) add beyond plain book-to-market.
2. **The value tilt is mostly risk, not return.**
   - The portfolio is consistently about one standard deviation cheaper than the benchmark.
   - That tilt causes about 40% of active risk, but over 14 years it added only about 0.3% a year: +2.2% in 2001–07, −1.6% in 2008–14.
3. **The small-company tilt added a modest, steady amount,** about 0.8% a year, positive in both halves.
4. **The latest strategy removed the accidental market-beta tilt.** Beta exposure went from +0.14 to +0.01, which turned a −0.27% drag into zero. Sizing bets by stock-specific volatility was designed to do this.
5. **Selection was much stronger before 2008.**
   - 2001–07: 4.7% a year, t 5.0.
   - 2008–14: 2.3% a year, t 1.4.
   - The edge is real in this sample, but it shrank.

## Limits

- **The data is the course's synthetic dataset.** The factors come from its own 500-stock universe, so "known factors" here means these four characteristics and the sectors, not an external factor model.
- **The signals were chosen on these same years,** and several strategy variants were tried, so the t-statistics overstate the evidence.
- **The 2015–2020 validation years were not used.**
- **Selection includes everything those factors miss,** including any factor not modeled here (profitability or investment factors, for example). It is an upper bound on pure stock-picking skill.
