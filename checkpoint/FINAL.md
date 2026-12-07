# Final results: validation, road to dollars, capacity and sealed-test forecast

All numbers come from `python -m checkpoint.final_report` (see [final_report.py](final_report.py)), with outputs saved in [final/](final). The strategy is the final `strategy.py`, with a 5% predicted tracking-error ceiling. Every strategy choice was fixed on 2001–2014 before the 2015–2020 validation was run. That validation ran **once**, on December 6, 2026, and nothing was changed afterwards.

```sh
pip install -r requirements.txt
python -m checkpoint.final_report validate                  # 2001-2020 run + fresh 2015 start
for a in 0.25e9 0.5e9 1e9 2e9 5e9 10e9 20e9 50e9 100e9; do
  python -m checkpoint.final_report capacity --aum $a       # development years only
done
python -m checkpoint.final_report summarize                 # writes final/summary.json
```

## 1. Development vs validation ($1bn, net of costs)

| | Development 2001–2014 | **Validation 2015–2020** | All 2001–2020 |
|---|---:|---:|---:|
| Months | 168 | 72 | 240 |
| Active return before costs | 5.09% | **−1.87%** | 3.01% |
| Trading costs | 0.57% | 0.41% | 0.52% |
| **Active return after costs** | **4.52%** | **−2.27%** | 2.48% |
| t-statistic of net active return | 3.39 | −1.18 | 2.23 |
| Dollars a year on $1bn | +$45.2m | **−$22.7m** | +$24.8m |
| Predicted tracking error (mean) | 4.77% | 4.75% | 4.77% |
| Realized gross tracking error | 5.01% | 4.72% | 5.00% |
| Net information ratio | 0.91 | −0.48 | 0.50 |
| One-way turnover | 97.8% | 89.5% | 95.3% |
| Active share / holdings | 77.6% / 114 | 84.4% / 76 | 79.7% / 103 |
| Transfer coefficient | 0.50 | 0.39 | 0.46 |
| Worst active drawdown | −17.0% | −16.7% | −17.0% |
| Fund return / benchmark return | 11.6% / 7.1% | 11.3% / 13.6% | 11.5% / 9.0% |
| Net portfolio Sharpe | 0.624 | 0.657 | 0.635 |

**What the validation shows:**

- **The edge did not survive out of sample.** The paper long-short spread of the composite score fell from **+12.1% a year (t = 5.0)** in development to **−1.5% (t = −0.5)** in validation. The long-only fund trailed the benchmark by 2.3% a year after costs.

  | Validation year | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 |
  |---|---:|---:|---:|---:|---:|---:|
  | Net active return | +0.7% | −5.1% | −1.6% | −3.3% | +3.8% | −8.3% |

- **The risk side held up.** Predicted tracking error averaged 4.75% against 4.72% realized, so the calibrated risk model stayed honest on unseen years, close to the ~5% mandate.
- **Sharpe is misleading here.** Validation Sharpe (0.657) is higher than development's only because the benchmark returned 13.6% a year. Sharpe measures the whole fund, which is mostly market. The committee's question is the active return, which was negative.

**Each signal in validation.** The registered protocol was run unchanged with `python -m signal_research.validation` (outputs in [signal_research/results/validation/](../signal_research/results/validation)). It re-scores 2001–2014 with today's pipeline and scores 2015–2020 once, using monthly Spearman IC, the top-minus-bottom quintile spread and six-lag HAC t-statistics.

| Signal | 2001–14 IC (t) | 2001–14 spread / yr (t) | **2015–20 IC (t)** | **2015–20 spread / yr (t)** |
|---|---:|---:|---:|---:|
| Asset growth (low is better) | 0.017 (4.5) | +4.6% (4.9) | −0.007 (−0.9) | **−3.4% (−1.6)** |
| Cash-flow yield | 0.035 (4.8) | +8.7% (4.6) | −0.008 (−0.7) | **−1.9% (−0.9)** |
| Forward earnings yield | 0.039 (3.1) | +11.3% (3.4) | −0.010 (−0.7) | **−2.5% (−0.8)** |

All three passed t > 3 in development. All three turned slightly negative in validation, and none of those negatives is statistically significant either. They faded together rather than one breaking: consistent with characteristics that "used to predict and stopped", or with development results inflated by selection.

## 2. The road from paper to dollars ($1bn)

| Step | Development 2001–2014 | Validation 2015–2020 |
|---|---:|---:|
| Paper long-short (composite top − bottom quintile, gross, equal-weight) | 12.13% | −1.52% |
| Long-only optimized portfolio, gross active return | 5.09% | −1.87% |
| After trading costs | 4.52% | −2.27% |
| **Dollars a year on $1bn** | **+$45.2m** | **−$22.7m** |

In development, portfolio limits kept about 42% of the paper spread, and costs left 37% of it. This matches the guest lecture's lesson: most of a paper return does not reach the fund. Validation then removed the rest.

## 3. Capacity (development years, optimizer sized to each fund)

| Fund size | Net active | Dollars a year | Costs | Turnover | Holdings | Largest stake in a company (median month) | Months owning > 5% of some company |
|---|---:|---:|---:|---:|---:|---:|---:|
| $0.25bn | 5.03% | $13m | 0.47% | 109% | 103 | 0.2% | 0 |
| $0.5bn | 4.79% | $24m | 0.53% | 104% | 107 | 0.3% | 0 |
| **$1bn** | 4.52% | $45m | 0.57% | 98% | 114 | 0.6% | 0 |
| $2bn | 4.16% | $83m | 0.58% | 90% | 128 | 1.1% | 0 |
| **$5bn** | 3.74% | **$187m** | 0.58% | 78% | 148 | 2.5% | **0** |
| $10bn | 3.71% | $371m | 0.54% | 68% | 167 | 4.6% | 45 of 168 |
| $20bn | 3.72% | $745m | 0.47% | 57% | 191 | 8.5% | 143 |
| $50bn | 3.48% | $1,742m | 0.33% | 39% | 230 | 15.6% | 153 |
| $100bn | 3.22% | $3,219m | 0.24% | 29% | 275 | 17.5% | 160 |

**Under the supplied cost model, dollars keep rising up to $100bn.** The 20%-of-volume trade limit caps impact per trade, so a larger fund simply trades less: turnover falls from 98% to 29%. Costs therefore never overtake the gains.

**The binding limit is ownership, which the engine does not charge for.** From about $10bn, the fund would often hold more than 5% of a company (a regulatory disclosure threshold), and from $20bn more than 8%. Our capacity estimate is about **$5bn: the largest tested size that never owns more than 5% of a company**. On the development numbers that earns about $187m a year.

These dollars assume the development-period edge. With the validation result, the realistic dollar figure at any size is close to zero or negative.

## 4. Sealed-test rehearsal and runtime

The sealed test starts a fresh strategy at the end of 2020, so the risk-model scale has no history for its first 12 months. A fresh start on 2014-12-31 shows the effect:

| Fresh start from 2015 | First 12 months | Next 60 months |
|---|---:|---:|
| Predicted / realized gross tracking error | 3.83% / 3.68% | 4.68% / 4.86% |
| Net active return | +0.2% | −2.9% |

**Fix for the fresh start (trial S14, made after the validation run).** The sealed test starts a new strategy at the end of 2020, so the risk-model scale has none of its own history yet. The strategy now loads [calibration_seed.json](../checkpoint_risk/calibration_seed.json): the 36 monthly forecast misses for January 2018 to December 2020 from the continuous run, all known before the sealed period. Built with `python -m checkpoint.final_report seed`, it gives a starting scale of k = 1.26. The run's own months replace seeded ones as they arrive, and no month after a decision is ever used.

| Check | Result |
|---|---|
| 2001–2020 run and 2015 fresh start, rerun | **identical to the last digit** (the seed is never in their past without their own data) |
| Fresh start on 2017-12-31 with a seed for 2015–2017 (rehearsal) | first-year scale 1.18; predicted / realized TE 4.63% / 4.24%; whole run 4.67% |
| Same start without the seed | first-year scale 1.00; predicted / realized TE 3.93% / 4.21%; whole run 4.79% |

**A fresh start does not jump to about 6%.** It begins at benchmark weights, and the volume and cost limits take months to build positions. Its first year ran at 3.7% (2015 start) and 4.2% (2018 start) either way. The seed makes the first year's *prediction* honest without raising risk.

- **The fresh start ran cleanly:** zero fallback months.
- **Speed is well within the limit.** 72 months took 18 seconds, and a clean install with the newest pip versions reproduced the same results. The limit is 10 minutes for 60 months.

## 5. Sealed-test forecast, 2021–2025 (draft for the team to agree)

**What the forecast weighs:**

| Evidence | Annual net active return | How to treat it |
|---|---:|---|
| Development (in-sample) | +4.5% | 27 tries chosen on these years (S14 came later and changes no backtest number), so heavily discounted. The guest lecture saw more than ¾ of a paper return lost. |
| Validation (out of sample) | −2.3% (standard error about 1.9%) | The only clean out-of-sample estimate |
| Paper spread in validation | −1.5% | The signals themselves stopped working |

Weighting the clean validation estimate about equally with a development figure cut by three quarters (+1.1%) gives roughly −0.6%.

**Expected net active return after costs: about −0.5% a year (≈ −$5m on $1bn).**

- **90% range: −5% to +4% a year.** This combines about 1.4% uncertainty about the true edge with the noise of 60 months at about 5% tracking error (5% ÷ √5 ≈ 2.2% a year).
- **Costs:** expected 0.4–0.6% a year.

**Expected tracking error: about 4.8% a year over 2021–2025, 90% range 4.0%–5.8%.**

- Realized risk tracked prediction in both periods: 5.0% in development, 4.7% in validation.
- The seeded scale starts the sealed run corrected (k = 1.26 from 2018–2020).
- A fresh start builds positions from benchmark weights, so the first year usually runs a little lower (4–5%).
- Sixty months of data move a tracking-error estimate by about ±10%, and a crisis year could push it higher.

**Why we would still present this strategy:**

- The process is honest: point-in-time data, logged trials, a held-out validation.
- Risk is controlled and predictable.
- What remains is a modest, uncertain edge that may have decayed.
- The committee should treat it as a low-conviction mandate, not a $45m-a-year strategy.

## Limits

- **The data is the course's simulated universe.**
- **Capacity treats the development-period alpha as given,** and does not model price impact from holding large stakes.
- **The forecast ranges are judgment built on the numbers above,** not a fitted model.
- **The full log of what we tried** is in [trials.csv](../signal_research/trials.csv) (14 signals) and [strategy_trials.csv](../signal_research/strategy_trials.csv) (14 strategy variations): **28 tries in total**.
