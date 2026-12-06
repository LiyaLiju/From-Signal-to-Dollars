# Company-month research panel

Build the development panel from the repository root. The command takes the ten supplied CSVs from `data/` and writes `outputs/features/development.csv.gz`. The archive has one row per observed company and decision month, sorted by date and company. Generated exports stay local.

```sh
python3 -m pip install numpy pandas
python3 -m research_data
python3 -m unittest discover -s tests -p 'test_research_data.py' -v
```

The course release produces **116,083 development rows**, with 500 eligible benchmark members at each of 168 decision dates (84,000 eligible observations). To select the features in Python:

```python
from research_data import FEATURES, load_panel

panel = load_panel("data")
universe = panel.loc[panel["eligible"], ["date", "holding_month", "company_id", *FEATURES]]
```

Use `build_panel(data, split="all", through=date)` for an existing dictionary from `fp_engine.load_data` or `fp_engine.cut_data`. It returns history through that date. For a single cross section, select rows where `panel["date"] == date`. Returns on the decision row are already realized. For later research, align the outcome separately by company and exact `holding_month`, preserving final delisting returns.

## Dates and research periods

A decision at the close of month `date` earns the following calendar month's return. `holding_month` is that next month-end. The development command applies its upper cutoff before computing features and retains earlier history for windows. All feature parameters are fixed and every calculation uses data available at its decision date.

| CLI split | Holding months in the output | Decision dates |
|---|---|---|
| `warmup` | Through Dec 2000 | Through Nov 2000 |
| `development` (default) | Jan 2001 – Dec 2014 | Dec 2000 – Nov 2014 |
| `validation` | Jan 2015 – Dec 2020 | Dec 2014 – Nov 2020 |
| `all` | All available decisions | The Dec 2020 decision has a Jan 2021 holding month and is tagged `after_validation` |

`--through YYYY-MM-DD` limits the **decision date**, inclusive. Earlier observations remain available for lagged features. `--data DIR` changes the source directory. `--output PATH.csv.gz` changes the destination. Example for a development checkpoint:

```sh
python3 -m research_data --through 2012-12-31 --output outputs/features/through_2012.csv.gz
```

## Source columns and units

| File | Columns used in the panel | Interpretation |
|---|---|---|
| market_cap | company_id, date, market_cap | Month-end capitalization in USD millions. These rows define the panel, including the listing month. |
| returns | ret, delist_flag, delist_reason | Decimal monthly total return, including dividends and the final delisting return. Final event types are failure, acquired, or other. A listing month can have no return record. |
| benchmark | weight | End-of-month portfolio weight, in fractions of one. Missing means the company has no membership row. |
| benchmark_returns, risk_free | bench_ret, rf | Realized monthly benchmark and risk-free returns, both decimal. |
| sectors | sector, ipo_date | Sector and listing date for an issuer known by the decision date. |
| fundamentals | fiscal_period_end, report_date, book_equity, total_assets, earnings, sales, operating_cash_flow | Latest known fiscal quarter. Book equity and assets are levels. The other three are single-quarter flows. Values are in USD millions. |
| estimates | earnings_forecast_12m, n_analysts | Rolling forward 12-month consensus for **total** earnings in USD millions, plus analyst count. |
| alt_data | web_traffic_index | Positive unitless index for covered company-months starting in 2012. |
| liquidity | adv_usd_m | Average daily dollar trading volume in USD millions per day. |

Column names in the second column match the source CSVs. The [course data guide](../README.md#conventions-that-matter) defines the original timing conventions. The supplied returns support return-based features. The files contain no traded OHLC series.

## Feature definitions

`t` denotes the decision month-end. Lags refer to exact calendar months for the same company. The columns below contain unstandardized measurements with the signs shown.

| Panel column | Calculation and units |
|---|---|
| forecast_revision_1m | (Current forecast − prior-month forecast) / prior-month market cap. Both estimates require positive analyst coverage. |
| forward_earnings_yield | Current 12-month forecast / current market cap. |
| analyst_change_1m | Current analyst count − prior-month count, in analysts. An observed zero is a valid count. |
| traffic_growth_yoy | Current web index / index exactly 12 months earlier − 1. Both values must be positive. |
| seasonal_earnings_change_to_cap | (Latest published quarterly earnings − same fiscal quarter one year earlier) / current market cap. This seasonal change is the proxy for earnings news. The data supply a 12-month forecast, so a matched quarterly analyst surprise is unavailable. |
| book_to_market | Latest usable book equity / current market cap. |
| cash_flow_yield | Trailing four-quarter operating cash flow / current market cap. |
| accruals_to_assets | (Trailing four-quarter earnings − trailing four-quarter operating cash flow) / average of latest and year-ago assets. |
| asset_growth_yoy | Latest assets / assets four fiscal quarters earlier − 1. |
| momentum_12_1 | Compound the 12 returns from t−12 through t−1, skipping the decision month's return, consistent with the supplied example's window. |
| reversal_1m | Negative of the total return at t. |
| volatility_12m | Sample standard deviation of the 12 returns through t, multiplied by √12. Higher values mean higher annualized volatility. |

Ratios, growth, returns and volatility are decimals. A missing input gives a missing feature. Return windows require 12 consecutive observed monthly returns. Factor-residual momentum depends on the later risk model. Failure probabilities require a horizon and a model trained on matured events. The dated raw returns and delisting reasons are available for those stages.

## Availability and accounting quality

- Exact company-month joins preserve listings, final delisting months, and historical benchmark exits. `benchmark_member` means there is a membership row that month. `eligible` additionally excludes a company delisting that month. `return_available`, `forecast_available`, and `traffic_available` describe contemporaneous coverage. `forecast_coverage_conflict` flags inconsistent analyst counts and forecast presence. Counts, original forecasts and uncovered web rows keep their original values or missingness.
- Reports enter on `report_date`, including disclosures published on the decision date. `disclosure_date` is the latest date on which any financial report was published for that issuer. `fiscal_period_end` and `report_date` identify the newest fiscal quarter known at that point. A late older filing can supply a missing trailing quarter without replacing the newer quarter. `report_age_days` gives the age of the newest fiscal quarter's report. Available reports carry forward with their dates.
- Each raw accounting field has a matching `_quality` column. `missing` denotes a blank reported field. `invalid_sign` flags negative sales or nonpositive assets. `large_magnitude` flags an absolute value above 100 times the median absolute value of the previous eight disclosures, with at least four nonzero, sign-valid prior values. `small_magnitude` applies the same reference to sales and total assets only, flagging an absolute value below one hundredth of it; earnings, cash flow and equity can genuinely approach zero, so they are not screened from below. Same-day releases use fiscal-date order. The median uses the raw prior magnitudes. This fixed rule screens for possible unit errors and can miss an error or flag a genuine change. Negative earnings, cash flow and equity can be valid. `ok` passes the screen. Before the first disclosure, the quality field is blank.
- Flagged fields become missing only in the calculations that use them. Original reported values remain available. Each `_ttm` flow sums the four specific fiscal quarters ending at the latest known quarter, requiring four published, usable values for that field. `ttm_quarters_available` counts published quarters in that window, including those with missing or flagged fields. `book_equity_usable`, `total_assets_usable`, `assets_year_ago`, and `earnings_change_yoy` expose the inputs to the ratios.
- The original release contains one row per company and fiscal quarter. Duplicate keys and ambiguous fiscal-month versions raise an error. The loader also checks source joins, listing dates, delisting chronology and monthly benchmark weight totals. The tests verify the research-period benchmark by weighting current returns with the preceding month's holdings.

The export uses UTF-8 CSV with blank missing values and ISO dates. Gzip encoding has a fixed timestamp and omits filenames, so rebuilding the same release with the same Python, pandas and NumPy versions gives identical bytes. The development build was checked with pandas 2.3.3 and NumPy 2.3.5.
