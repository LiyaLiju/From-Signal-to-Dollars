# From Signal to Dollars | November 30 checkpoint

*Historical record of the November 30 update. Its numbers come from the code at commit [2e6d19c](https://github.com/LiyaLiju/From-Signal-to-Dollars/tree/2e6d19c82616649d3555e4de7891c9aef82708e9). Final results are in [FINAL.md](FINAL.md) and the [README](../README.md).*

**0:00–0:40 · What runs today.** We ran a simulated $1 billion long-only portfolio through 168 monthly rebalances. From January 2001 through December 2014 it beat the supplied benchmark by **4.27% per year after trading costs**. We selected the signals on these same years, so the result measures development performance. The 2015–2020 holdout remains reserved. [Official run summary](https://github.com/LiyaLiju/From-Signal-to-Dollars/blob/2e6d19c82616649d3555e4de7891c9aef82708e9/checkpoint/results/summary.json)

**0:40–1:40 · Which ideas survived?** Our proposal asked whether prices adjust slowly to news. We registered 14 signals, ranked the benchmark’s companies each month and compared the next month’s return on the top and bottom fifths. Three signals cleared our prespecified t-statistic threshold of 3 after accounting for serial correlation.

| What the signal favored | Mean monthly top-minus-bottom spread before costs | Spread t-statistic |
|---|---:|---:|
| Slower year-over-year asset growth | 0.39% | 4.90 |
| More trailing operating cash flow per dollar of market cap | 0.72% | 4.63 |
| More forecast earnings per dollar of market cap | 0.94% | 3.39 |

Forward earnings yield measures the level of expected earnings relative to valuation. One-month forecast revisions, our more direct test of the news hypothesis, missed the cutoff at 2.15. Valuation and slow asset growth explain why these three candidates entered the portfolio. Whether they added return beyond known factor exposures remains open. [Signal results](../signal_research/results/REPORT.md) · [All 14 trials](../signal_research/trials.csv)

**1:40–2:50 · How we invested.** At each month-end we used the current benchmark members and accounts published by that date. We clipped extreme readings, standardized each signal and gave all three equal weight. A missing reading contributed zero. An assumed information coefficient of 0.03 and trailing monthly volatility converted each combined score into an expected active return. [Alpha assumptions](https://github.com/LiyaLiju/From-Signal-to-Dollars/blob/2e6d19c82616649d3555e4de7891c9aef82708e9/signal_research/CHECKPOINT_ALPHA.md)

The optimizer estimated five common risk factors from the trailing 36 months. We set a 5% annual tracking-error budget and limited deviations from the benchmark to two percentage points per stock and five per sector. The ordinary trade limit was 20% of one day’s average dollar volume. Starting from benchmark holdings, the course engine charged half the bid–ask spread plus market impact on each trade. Each new portfolio earned the next month’s total returns, including terminal returns on delistings. [Portfolio rules](https://github.com/LiyaLiju/From-Signal-to-Dollars/blob/2e6d19c82616649d3555e4de7891c9aef82708e9/checkpoint_risk/METHODS.md) · [Replay instructions](https://github.com/LiyaLiju/From-Signal-to-Dollars/blob/2e6d19c82616649d3555e4de7891c9aef82708e9/checkpoint/README.md)

**2:50–4:15 · What reached the fund.** Gross outperformance averaged **4.96% a year**. Trading took **0.69%**, leaving **4.27% net**. On a fixed $1 billion, that works out to **$49.6 million gross less $6.9 million in costs, or $42.7 million net per year**. The engine annualizes the average monthly active return. These dollars describe an annual average over development.

| Portfolio result | January 2001–December 2014 |
|---|---:|
| Mean predicted annual tracking error | 4.46% |
| Realized annual tracking error, gross / net | 5.56% / 5.54% |
| Net information ratio | 0.77 |
| Annual one-way turnover / mean active share | 93.6% / 86.5% |
| Mean transfer coefficient / mean holdings | 0.48 / 78 |
| Worst drawdown in the engine’s compounded net active returns | −18.19% |

The model put average risk inside its budget, but realized gross tracking error exceeded its prediction by 1.10 percentage points. The deepest active drawdown ran from May 2006 to March 2010. Eight rebalances required relaxing the ordinary member trade limit to make the portfolio feasible. Those episodes give us specific months to examine for risk and execution. [Monthly results](https://github.com/LiyaLiju/From-Signal-to-Dollars/blob/2e6d19c82616649d3555e4de7891c9aef82708e9/checkpoint/results/monthly.csv) · [Holdings ledger](https://github.com/LiyaLiju/From-Signal-to-Dollars/blob/2e6d19c82616649d3555e4de7891c9aef82708e9/checkpoint/results/holdings.csv.gz)

**4:15–5:00 · What we cut and what remains.** Eleven candidates stayed out, including web traffic, which had only 23 measurable holding months, and the failure signal, which missed the research cutoff. The three-signal path now runs from published accounts and forecasts to holdings, costs and net returns. Next we’ll examine the risk gap, attribute returns to market, size, value, momentum and sectors, and test how costs change with fund size. We’ll freeze those development choices before evaluating 2015–2020 once.
