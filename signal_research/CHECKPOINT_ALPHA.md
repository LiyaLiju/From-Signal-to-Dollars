# Three-signal checkpoint alpha

At each month-end the checkpoint equally weights lower asset growth, higher operating cash-flow yield, and higher forward earnings yield. These are the three signals that passed the registered spread test over 2001–2014. Choosing the signals using that period makes the resulting portfolio backtest a **development result**, including its early years.

The December 4 strategy uses percentile ranks. At each decision date, rank the finite observations for each signal across current benchmark members, giving tied values their average rank. Divide ranks by the observed member count, subtract their mean and divide by their population standard deviation. Missing values receive zero. A signal also contributes zero if fewer than two distinct values are observed.

Reverse the ranked asset-growth score, give each of the three signals one-third weight, then rescale the combined score to unit cross-sectional standard deviation when it varies. A member missing all three inputs has score zero. The team adopted this transformation after a development comparison with the [original clipped-score specification](https://github.com/LiyaLiju/From-Signal-to-Dollars/blob/2e6d19c82616649d3555e4de7891c9aef82708e9/signal_research/CHECKPOINT_ALPHA.md).

The monthly expected active return is `alpha = 0.03 × monthly volatility × score`. The IC of 0.03 is a fixed modeling assumption for the checkpoint. Volatility is the sample standard deviation over the last 24 calendar months, including the decision month, with at least 12 returns. A missing or zero estimate uses the current valid-member median, or 6% monthly if none exists. Model weights and the IC assumption are constant across the development backtest.

The accounting screen, published-quarter rules and definition of each raw feature are shared with the [research pipeline](../research_data/README.md). The strategy calls `CheckpointAlpha().forecast(data, date)` from [checkpoint_alpha.py](../checkpoint_alpha.py). It uses only reports published by the decision date, current benchmark membership, same-month cap and estimates, and realized return history. No saved research results enter that function.
