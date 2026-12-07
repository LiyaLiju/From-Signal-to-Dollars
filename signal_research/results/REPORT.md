# Proposal signal research, January 2001–December 2014

The 14 registered candidates were evaluated across 168 monthly decisions and 84,000 eligible benchmark company-months. Next-month outcomes include 131 final delisting returns. Each score is oriented so that higher means preferred.

**3 of 14 candidates passed the prespecified gross spread HAC t > 3 screen.**
Passing candidates in descending order of spread t were `asset_growth_yoy` (4.88), `cash_flow_yield` (4.63), `forward_earnings_yield` (3.39).

| Candidate | Scored / eligible | IC months | Mean IC | Spread months | Monthly top − bottom | 95% HAC interval | Spread t | Pass |
|---|---:|---:|---:|---:|---:|---:|---:|:---:|
| `forecast_revision_1m` | 100.0% | 168 | 0.039 | 168 | 0.70% | 0.06% to 1.34% | 2.15 | No |
| `forward_earnings_yield` | 100.0% | 168 | 0.039 | 168 | 0.94% | 0.40% to 1.49% | 3.39 | Yes |
| `analyst_change_1m` | 100.0% | 168 | 0.004 | 77 | -0.21% | -0.94% to 0.51% | -0.58 | No |
| `traffic_growth_yoy` | 5.9% | 23 | 0.001 | 23 | 0.15% | -0.46% to 0.77% | 0.50 | No |
| `seasonal_earnings_change_to_cap` | 94.4% | 168 | 0.014 | 168 | 0.14% | -0.10% to 0.39% | 1.16 | No |
| `book_to_market` | 97.7% | 168 | 0.016 | 168 | 0.41% | -0.14% to 0.96% | 1.46 | No |
| `cash_flow_yield` | 89.6% | 168 | 0.035 | 168 | 0.72% | 0.42% to 1.03% | 4.63 | Yes |
| `accruals_to_assets` | 77.4% | 168 | 0.016 | 168 | 0.36% | 0.07% to 0.65% | 2.41 | No |
| `asset_growth_yoy` | 94.7% | 168 | 0.017 | 168 | 0.38% | 0.23% to 0.54% | 4.88 | Yes |
| `momentum_12_1` | 99.5% | 168 | 0.023 | 168 | 0.24% | -0.45% to 0.94% | 0.68 | No |
| `reversal_1m` | 100.0% | 168 | 0.026 | 168 | 0.74% | 0.21% to 1.28% | 2.72 | No |
| `volatility_12m` | 99.5% | 168 | 0.015 | 168 | 0.37% | -0.05% to 0.79% | 1.72 | No |
| `residual_momentum` | 94.3% | 167 | 0.013 | 167 | 0.24% | -0.25% to 0.72% | 0.95 | No |
| `failure_safety` | 92.9% | 156 | 0.019 | 156 | 0.33% | -0.12% to 0.78% | 1.45 | No |

## Reading the results

* The proposal's forward earnings yield had a 0.94% monthly spread (t = 3.39). Upward one-month forecast revisions had a 0.70% spread (t = 2.15). Yield measures the forecast level relative to price; revisions measure changes in forecasts. Evidence for the level alone cannot establish a delayed response to new information.
* Traffic growth has 23 evaluable holding months (Feb 2013–Dec 2014), with 43.3% coverage during those months. Its estimate describes the covered subset over a shorter period.
* Analyst coverage changes are discrete. After excluding boundary ties, the median realized analyst-change legs have 75 top names and 76 bottom names versus a target of 100 each on measurable months. Only 77 of 168 months support both legs under the tie rule.
* The failure-safety spread is measurable in 156 months with 100.0% coverage in those months. The expanding failure model requires at least five matured failure events before its first fit.

The spread is the gross return to one equally weighted top leg less one equally weighted bottom leg. Its relevance to a $1bn long-only fund depends on benchmark weights, feasible active positions, trading costs and capacity. These are development estimates. The interval on each row describes uncertainty for that single candidate; the shared sample and related signals matter when reading all 14.

The [protocol](../PROTOCOL.md) specifies directions, eligibility, tie handling, minimum samples and six-calendar-month Bartlett inference. The [trial register](../trials.csv) records all attempts. The [monthly file](monthly.csv) includes coverage, delisting counts, tail counts, leg returns and reasons for missing statistics. The [summary](summary.csv) also contains IC inference, unrounded screening decisions and arithmetic annualized spreads.
