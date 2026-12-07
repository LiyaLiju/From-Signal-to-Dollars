# Monday checkpoint portfolio rules

Protocol fixed before running the checkpoint portfolio. The holding period is January 2001 through December 2014, with the first rebalance on December 31, 2000 and the last on November 30, 2014. The fund size is fixed at $1 billion. Use the three-signal monthly active-return forecast supplied by CheckpointAlpha. Report the risk the portfolio can implement under these rules, including any shortfall from the 5% target. Do not recalibrate the rules against portfolio outcomes. (That was the November 30 protocol. Every rule changed since then, after seeing development results, is logged with its reason in [strategy_trials.csv](../signal_research/strategy_trials.csv).)

## Covariance at the rebalance

Use the trailing 36 calendar months of monthly total returns through the decision date, restricted to current benchmark members. Three years of history are available before the first decision. Estimate five principal components of standardized returns. This small fixed factor count captures common movements while leaving a substantial part of variation in specific risk. Estimate the components in the time dimension, so a singular 500-stock sample covariance does not require inversion.

A stock needs 12 observed months and positive sample volatility to enter the fit. Center and scale its observed months, set absent standardized returns to zero and normalize by its observed degrees of freedom. Retain 75% of the estimated common covariance and put the remaining variance on the diagonal. Specific variance therefore includes the residual variance and at least 25% of measured total variance. Use a 2% monthly volatility floor. For a shorter history, use the sector median factor loadings and the sector median specific variance, with a universe median fallback. If even a universe estimate is unavailable, use 8% monthly independent volatility. Diversification and risk constraints still apply.

## Calibrating the risk model to recent misses

Unscaled, this model under-predicted realized active risk in development. With a 4.5% ceiling, percentile-ranked signals and specific-volatility sizing, predicted tracking error averaged 4.19% and realized gross tracking error was 5.65%. Each decision therefore multiplies every modeled volatility by a scale k (covariance by k²). The code is in `checkpoint_risk/calibration.py`.

For every completed holding month, compute z = the target portfolio's realized gross active return ÷ the unscaled model's predicted monthly tracking error at that decision. Here k is the root mean square of the latest 36 z values, clipped to [0.5, 2]. A correct model gives k ≈ 1. With fewer than 12 completed months, k = 1. A benchmark holding with zero forecast gives no z. The scale only uses months completed by the decision date. Holdings with no return that month contribute nothing.

The scale lives in the strategy module, so decisions must arrive in date order. A call at or before an earlier decision date starts a new history from that date. A run that starts fresh, such as a validation run beginning in 2015, is unscaled for its first 12 months.

The tracking-error ceiling applies to the scaled forecast. Diagnostics report the scaled forecast (`predicted_te_annual`), the unscaled one (`raw_predicted_te_annual`) and `risk_scale`.

**Development evidence (2001–2014, 4.5% ceiling, percentile ranks and specific-volatility sizing; setting fixed before the run, one try):**

| | Unscaled | Scaled |
|---|---:|---:|
| Realized gross TE | 5.65% | 4.73% |
| Net Sharpe | 0.650 | 0.617 |
| Net information ratio | 0.90 | 0.92 |

The scaling lowers both return and risk. It also makes the forecast close to the realized result. The method was chosen after studying the same development years, and several other variants were tried there. The 2015–2020 validation years have not been used.

## Objective and constraints

Maximize the supplied expected monthly active return less one-third of the estimated one-way cost of changing positions. Three months is a fixed planning horizon for amortizing an entry cost on persistent positions. The backtest engine charges the **full supplied cost** each month. The objective uses the supplied half-spread and impact coefficient. In the impact term, approximate the square root of participation by its tangent at 10% of one day's ADV. This gives a convex quadratic total cost, exact at 10% ADV and conservative elsewhere. Daily volatility uses the supplied engine convention of 12 monthly returns, at least six, divided by the square root of 21, with the cross-sectional median for short histories.

- Fully invest in current benchmark constituents with nonnegative weights.
- Limit each active stock weight to ±2 percentage points and each active sector weight to ±5 percentage points. These are limits relative to the current benchmark, so the benchmark itself is always a feasible risk allocation.
- Limit annual ex-ante tracking error to 4.5%, computed as the square root of 12 times the modeled monthly active variance. The mandate asks for about 5% realized tracking error. With the scaled risk model, a 5% ceiling realized 5.0% over 2001–2014, and 4.5% realized 4.7%. The final strategy keeps 4.5% to leave a margin under the mandate (trials S11–S15 in [strategy_trials.csv](../signal_research/strategy_trials.csv)). Use this as a risk budget. The net forecast and other constraints determine how much is worth spending.
- Size each member trade from its **drifted weight**, restricting it to 20% of one day's average dollar volume at $1bn. This is an execution assumption for a monthly rebalance. Forced exits of former benchmark constituents must be completed. Cash from delistings and exits can be reinvested within the full-investment constraint.
- If membership changes, price drift or cash make the member trade bounds infeasible, first minimize total excess above those bounds subject to all portfolio and risk constraints. Then optimize the original objective with that minimum excess (plus numerical tolerance). Record member trade exceptions and forced exits separately.

If the optimizer or alpha forecast fails, remove former members and normalize the surviving holdings. Carry those weights only when the same as-of covariance and sector data verify the predicted tracking-error, stock and sector bounds. An empty portfolio, a breach, or unusable risk inputs triggers a switch to the normalized current benchmark, whose active risk is zero. Log the fallback, the forecast for the returned portfolio, forced exits, and any excess over the ordinary member volume bound. If the excess cannot be measured, record it as missing. A missing or invalid benchmark raises an error.

For the transfer coefficient, compute the dollar-neutral, unconstrained mean–variance active demand from the same covariance and alpha. Report the Pearson correlation across current names between that demand and the implemented active weights. A zero-dispersion vector yields a missing coefficient. Predicted tracking error uses gross portfolio risk; the engine can compare it with realized net active-return volatility. The strategy reads the engine's as-of inputs and the engine's incoming weights. Evaluate only through the fixed development loader.

## Run and inspect

From the repository root, install the numerical dependencies with `python -m pip install -r checkpoint_risk/requirements.txt`. The optimizer uses the Clarabel conic solver. Run the risk tests with `python -m unittest discover -s tests -p 'test_checkpoint_risk.py' -v`. They include a fixed development-data engine replay and synthetic cases with a binding risk limit and mandatory liquidity exceptions.

Call `strategy.build_portfolio(data, date, current_weights)` through the supplied engine, then call `strategy.last_diagnostics()` on that same module instance before the next decision. With the supplied `load_strategy` helper, the equivalent accessor is `build.__globals__["last_diagnostics"]()`. Predicted TE is an annual decimal. Active share, maximum active weights, forced exits and excess above ADV limits are fractions of portfolio value. Forced exits are outside the optimization universe; they remain chargeable by the engine. The transfer coefficient is dimensionless.
