# Replaying the development signal research

From the repository root, run:

```sh
python3 -m pip install numpy==2.3.5 pandas==2.3.3
python3 -m signal_research
python3 -m unittest discover -s tests -p 'test_signal_research.py' -v
python3 -m unittest discover -s tests -p 'test_advanced_signals.py' -v
```

The runner builds the existing research panel in memory from the ten course CSVs. It passes the decision-period dictionary with pre-2001 history and the complete all-issuer development panel to `advanced_signals(data, panel)`. The resulting panel covers 168 decisions and is masked to eligible benchmark members before the outcome join. The only command-line options for inputs and outputs are `--data DIR` and `--output DIR`. The calendar is fixed in [source.py](source.py). There are no external data feeds or random seeds.

Read the [short report](results/REPORT.md) for the development findings. The [trial register](trials.csv) gives the formula, research hypothesis and locked direction for each of the 14 trials. Join it to the [summary](results/summary.csv) by `trial` for the outcome of every attempt. The [protocol](PROTOCOL.md) records the rules that were fixed before evaluation. The 12 base columns are documented in the [panel guide](../research_data/README.md); the two walk-forward estimates are in [advanced.py](advanced.py).

The [monthly CSV](results/monthly.csv) has one row per trial and scheduled holding month. `coverage` is the fraction of eligible issuers with a finite input. `target_per_tail` is 20% of the covered cross section rounded down, and `top_n` and `bottom_n` are realized tail sizes after excluding boundary ties. Returns and spreads are decimal monthly fractions, with blank cells for unmeasurable metrics. The status fields distinguish insufficient coverage, constant inputs or outcomes, and small tails. The summary reports individual metric counts, six-lag HAC standard errors, t-statistics and confidence intervals. The pass flag is calculated on the full-precision signed spread t. The [run record](results/run.json) records the environment, admitted input dates and counts, plus protocol, register, advanced code, and result hashes.

To verify a replay against the saved artifacts, use a fresh output directory and compare its four files with `signal_research/results/`. The reference run used Python 3.14.5, NumPy 2.3.5 and pandas 2.3.3. Numerical libraries and hardware can cause small floating-point differences, particularly in PCA.
