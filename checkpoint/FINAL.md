# Final results: validation, road to dollars, capacity and sealed-test forecast

All numbers come from `python -m checkpoint.final_report` (see [final_report.py](final_report.py)), with outputs saved in [final/](final) and charts in [final/charts/](final/charts). The strategy is the final `strategy.py` with a **4.5% predicted tracking-error ceiling**.

**How the validation years were used** (honest record, also in [strategy_trials.csv](../signal_research/strategy_trials.csv)):
1. Every signal and strategy choice up to trial S13 was made on 2001–2014.
2. The 2015–2020 validation was run once, on December 6, 2026, with a 5% ceiling.
3. Two changes came after that run:
   - **S14:** a seed for the sealed-test start. It changes no backtest number.
   - **S15:** back to a 4.5% ceiling, for a margin under the ~5% mandate. This was chosen on development numbers.
4. The validation figures below are therefore a **second look** at 2015–2020. The first look, at 5%, is shown alongside them.

```sh
pip install -r requirements.txt
python -m checkpoint.final_report validate                  # 2001-2020 run + fresh 2015 start
for a in 0.25e9 0.5e9 1e9 2e9 5e9 10e9 20e9 50e9 100e9; do
  python -m checkpoint.final_report capacity --aum $a       # development years only
done
python -m checkpoint.final_report seed                      # sealed-start seed from the 2001-2020 run
python -m checkpoint.final_report summarize                 # writes final/summary.json
python -m signal_research.validation                        # each signal, 2001-2014 vs 2015-2020
python -m checkpoint.charts                                 # charts (needs: pip install matplotlib)
```

![Cumulative net active return](final/charts/cumulative_active.png)

## 1. Development vs validation ($1bn, net of costs)

| | Development 2001–2014 | **Validation 2015–2020** | All 2001–2020 |
|---|---:|---:|---:|
| Months | 168 | 72 | 240 |
| Active return before costs | 4.90% | **−1.53%** | 2.97% |
| Trading costs | 0.54% | 0.39% | 0.50% |
| **Active return after costs** | **4.36%** | **−1.92%** | 2.47% |
| t-statistic of net active return | 3.45 | −1.00 | 2.32 |
| Dollars a year on $1bn | +$43.6m | **−$19.2m** | +$24.7m |
| Predicted tracking error (mean) | 4.43% | 4.45% | 4.43% |
| Realized gross tracking error | 4.73% | 4.68% | 4.78% |
| Net information ratio | 0.92 | −0.41 | 0.52 |
| One-way turnover | 97.2% | 91.4% | 95.5% |
| Active share / holdings | 74.8% / 127 | 82.2% / 83 | 77.0% / 114 |
| Transfer coefficient | 0.52 | 0.42 | 0.49 |
| Worst active drawdown | −14.0% | −15.6% | −15.6% |
| Fund return / benchmark return | 11.4% / 7.1% | 11.7% / 13.6% | 11.5% / 9.0% |
| Net portfolio Sharpe | 0.617 | 0.689 | 0.639 |

Validation with the 5% ceiling (the first look): net active −2.27% a year (t −1.18), realized tracking error 4.72%, net Sharpe 0.657.

**What the validation shows:**

- **The edge did not survive out of sample.** The paper long-short spread of the composite score fell from **+12.1% a year (t = 5.0)** in development to **−1.5% (t = −0.5)** in validation. The long-only fund trailed the benchmark by 1.9% a year after costs. The fund still earned 11.7% a year, just less than the benchmark's 13.6%.

  | Validation year | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 |
  |---|---:|---:|---:|---:|---:|---:|
  | Net active return | +1.6% | −5.2% | −1.5% | −2.9% | +3.8% | −7.3% |

- **The risk side held up.** Predicted tracking error averaged 4.45% against 4.68% realized, inside the ~5% mandate in both periods.
- **Sharpe is misleading here.** Validation Sharpe (0.689) is higher than development's only because the benchmark returned 13.6% a year. Sharpe measures the whole fund, which is mostly market. The committee's question is the active return, which was negative.

![Predicted vs realized tracking error](final/charts/tracking_error.png)

**Each signal in validation.** The registered protocol was run unchanged with `python -m signal_research.validation` (outputs in [signal_research/results/validation/](../signal_research/results/validation)). It re-scores 2001–2014 with today's pipeline and scores 2015–2020 once, using monthly Spearman IC, the top-minus-bottom quintile spread and six-lag HAC t-statistics. These signal figures do not depend on the ceiling.

| Signal | 2001–14 IC (t) | 2001–14 spread / yr (t) | **2015–20 IC (t)** | **2015–20 spread / yr (t)** |
|---|---:|---:|---:|---:|
| Asset growth (low is better) | 0.017 (4.5) | +4.6% (4.9) | −0.007 (−0.9) | **−3.4% (−1.6)** |
| Cash-flow yield | 0.035 (4.8) | +8.7% (4.6) | −0.008 (−0.7) | **−1.9% (−0.9)** |
| Forward earnings yield | 0.039 (3.1) | +11.3% (3.4) | −0.010 (−0.7) | **−2.5% (−0.8)** |

- All three passed t > 3 in development, and all three turned slightly negative in validation.
- None of those negatives is statistically significant either.
- They faded together rather than one breaking. That fits characteristics that "used to predict and stopped", or development results inflated by selection.

![Signals: research vs validation](final/charts/signal_validation.png)

## 2. The road from paper to dollars ($1bn)

| Step | Development 2001–2014 | Validation 2015–2020 |
|---|---:|---:|
| Paper long-short (composite top − bottom quintile, gross, equal-weight) | 12.13% | −1.52% |
| Long-only optimized portfolio, gross active return | 4.90% | −1.53% |
| After trading costs | 4.36% | −1.92% |
| **Dollars a year on $1bn** | **+$43.6m** | **−$19.2m** |

- **Development:** portfolio limits kept about 40% of the paper spread, and after costs 36% of it was left. This matches the guest lecture's lesson that most of a paper return does not reach the fund.
- **Validation** then removed the rest.

![Road to dollars](final/charts/road_to_dollars.png)

## 3. Attribution (development, final strategy)

From [ATTRIBUTION.md](ATTRIBUTION.md) (`python -m checkpoint.attribution`):

- **Selection beyond these factors:** 3.48% a year (t = 3.7) of the 4.90% gross. The rest came from sectors, size and value tilts.
- **Returns-based alpha** after market, size, value and momentum: 3.07% a year (t = 3.0).
- **In validation** that selection edge is what disappeared (section 1).

![Attribution](final/charts/attribution.png)

## 4. Capacity (development years, optimizer sized to each fund)

| Fund size | Net active | Dollars a year | Costs | Turnover | Holdings | Largest stake in a company (median month) | Months owning > 5% of some company |
|---|---:|---:|---:|---:|---:|---:|---:|
| $0.25bn | 4.84% | $12m | 0.44% | 107% | 117 | 0.2% | 0 |
| $0.5bn | 4.66% | $23m | 0.50% | 103% | 121 | 0.3% | 0 |
| **$1bn** | 4.36% | $44m | 0.54% | 97% | 127 | 0.6% | 0 |
| $2bn | 3.95% | $79m | 0.56% | 90% | 140 | 1.1% | 0 |
| **$5bn** | 3.59% | **$179m** | 0.57% | 79% | 159 | 2.4% | **0** |
| $10bn | 3.48% | $348m | 0.53% | 69% | 178 | 4.2% | 26 of 168 |
| $20bn | 3.44% | $689m | 0.47% | 58% | 202 | 7.7% | 130 |
| $50bn | 3.34% | $1,672m | 0.33% | 40% | 238 | 14.6% | 150 |
| $100bn | 3.06% | $3,061m | 0.25% | 29% | 280 | 17.5% | 160 |

**Under the supplied cost model, dollars keep rising up to $100bn.** The 20%-of-volume trade limit caps impact per trade, so a larger fund simply trades less: turnover falls from 97% to 29%. Costs therefore never overtake the gains.

**The binding limit is ownership, which the engine does not charge for.**
- From $10bn, the fund sometimes holds more than 5% of a company, a regulatory disclosure threshold.
- From $20bn, it usually does.
- Our capacity estimate is about **$5bn**: the largest tested size that never owns more than 5% of a company. On the development numbers that earns about $179m a year.

These dollars assume the development-period edge. With the validation result, the realistic dollar figure at any size is close to zero or negative.

![Capacity](final/charts/capacity.png)

## 5. Sealed-test start and runtime

The sealed test starts a fresh strategy at the end of 2020. A fresh start on 2014-12-31 shows how such a start behaves:

| Fresh start from 2015 | First 12 months | Next 60 months |
|---|---:|---:|
| Predicted / realized gross tracking error | 3.83% / 3.68% | 4.37% / 4.79% |
| Net active return | +0.2% | −2.7% |

**Seed for the sealed start (trial S14).** The risk-model scale needs 12 months of the strategy's own history. The strategy therefore loads [calibration_seed.json](../checkpoint_risk/calibration_seed.json):
- **What it holds:** the 36 monthly forecast misses for January 2018 to December 2020 from the continuous run, all known before the sealed period.
- **Effect:** a starting scale of **k = 1.42**. Built with `python -m checkpoint.final_report seed`.
- **Safeguards:** the run's own months replace seeded ones as they arrive, and no month after a decision is ever used.

| Check | Result |
|---|---|
| 2001–2020 run and 2015 fresh start, rerun with the seed present | **identical to the last digit** (the seed is never in their past without their own data) |
| Fresh start on 2017-12-31 with a seed for 2015–2017 (rehearsal) | first-year scale 1.28; predicted / realized TE 4.42% / 3.92%; whole run 4.53% |
| Same start without the seed | first-year scale 1.00; predicted / realized TE 3.93% / 4.21%; whole run 4.62% |

- **A fresh start does not jump above 5%.** It begins at benchmark weights, and the volume and cost limits take months to build positions. Its first year ran at 3.7% (2015 start) and 3.9–4.2% (2018 start).
- **The seed only changes the first year's prediction.** With it, the first-year forecast sits slightly above what happens rather than below it.
- **Zero fallback months** in every run.
- **Speed:** a clean install ran 60 months in 12–15 seconds on its own, and in up to 90 seconds with 14 jobs sharing the machine. The limit is 10 minutes. A clean install with the newest pip versions reproduced the same results.

## 6. Sealed-test forecast, 2021–2025 (draft for the team to agree)

**What the forecast weighs:**

| Evidence | Annual net active return | How to treat it |
|---|---:|---|
| Development (in-sample) | +4.4% | 29 tries in total, most chosen on these years, so heavily discounted. The guest lecture saw more than ¾ of a paper return lost. |
| Validation (out of sample) | −1.9% (standard error about 1.9%) | The closest thing to a clean out-of-sample estimate |
| Paper spread in validation | −1.5% | The signals themselves stopped working |

Weighting the validation estimate about equally with a development figure cut by three quarters (+1.1%) gives roughly −0.4%.

**Expected net active return after costs: about −0.5% a year (≈ −$5m on $1bn).**
- **90% range: −4.5% to +3.5% a year.** This combines about 1.4% uncertainty about the true edge with the noise of 60 months at about 4.6% tracking error (4.6% ÷ √5 ≈ 2.1% a year).
- **Costs:** expected 0.4–0.6% a year.

**Expected tracking error: about 4.5% a year, 90% range 3.7%–5.4%.**
- Realized risk was 4.7% in both development and validation at this ceiling.
- The seeded start (k = 1.42) and the build-up from benchmark weights make the first year run lower, about 4%.
- Sixty months of data move a tracking-error estimate by about ±10%, and a crisis year could push it higher.

**Why we would still present this strategy:**
- The process is honest: point-in-time data, logged trials, a held-out validation.
- Risk is controlled and predictable.
- What remains is a modest, uncertain edge that may have decayed.
- The committee should treat it as a low-conviction mandate, not a $44m-a-year strategy.

## Limits

- **The data is the course's simulated universe.**
- **Capacity treats the development-period alpha as given,** and does not model price impact from holding large stakes.
- **The forecast ranges are judgment built on the numbers above,** not a fitted model.
- **The full log of what we tried** is in [trials.csv](../signal_research/trials.csv) (14 signals) and [strategy_trials.csv](../signal_research/strategy_trials.csv) (15 strategy variations): **29 tries in total**.
