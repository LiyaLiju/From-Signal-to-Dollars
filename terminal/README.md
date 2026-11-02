# CS4973 Data Terminal

A local, read-only explorer for the CS4973 final-project dataset. It uses a React interface inspired by PersonalTerminal and a Python service that queries the supplied data locally. No market-data account or API key is needed.

## Run locally

In the shared `From-Signal-to-Dollars` repository, run these commands from the `terminal/` directory. In the standalone workspace, run them from this project directory.

Requirements: Node.js 20.19+ or 22.12+ and Python 3.10+. The Python service uses the standard library; there are no Python packages to install.

```bash
npm install
npm run dev
```

Open **http://localhost:5173**. This starts the React development server and the data service on `127.0.0.1:8765`. Stop both with `Ctrl+C` in the launching terminal.

For a production build served locally:

```bash
npm start
```

Open **http://localhost:8765**. This is local hosting; it does not publish the application or upload the dataset.

Other commands:

```bash
npm run build   # Build the frontend into dist/
npm test        # Run chart/data-service checks
```

## Explore the data

- **F1 Monitor:** benchmark history, sector composition, coverage, and universe summaries.
- **F2 Security:** select a company ID to inspect returns, accounting figures, analyst estimates, liquidity, web traffic, and benchmark membership.
- **F3 Compare:** overlay company histories and the benchmark using the same selected date range.
- **F4 Data Library:** inspect every original column and record, with filtering, sorting, pagination, and CSV export.
- **F5 Data Quality:** inspect missing fields, publication delays, and selected accounting anomaly flags.

Use F1–F5 to switch workspaces, or `/` / `Cmd+K` / `Ctrl+K` to focus command entry. Commands include `F1`–`F5` (type one and press Enter or GO), plus `MON`, `DES`, `COMP`, `DATA`, and `DQ`. Enter a company ID such as `C0812`, or combine it with `FA` (fundamentals), `RET`, `EST`, `LIQ`, `WEB`, `MCAP`, or `BW`; for example, `C0812 FA`. `HELP` lists the command syntax.

Charts show exact observations on hover. A selected chart observation links back to its source fields. Tables page through the matching records rather than attempting to render the entire dataset at once.

## Source and coverage

In the shared repository, the service automatically reads the ten CSV files in the sibling `../data/` directory. No separate download or duplicate copy is needed. In the standalone workspace it falls back to `~/Downloads/CS4973_Final_Project_Data-1.zip`, supplied with the course project. The second uploaded ZIP is byte-identical and is not imported twice. To use another location:

```bash
CS4973_DATA_ZIP="/absolute/path/CS4973_Final_Project_Data-1.zip" npm run dev
# Or read a directory containing the ten CSV files:
CS4973_DATA_DIR="/absolute/path/data" npm run dev
```

Source files remain unchanged. First launch imports the ten CSVs into the terminal's own `data/explorer.sqlite3` and writes `data/metadata.json`; later launches reuse this cache. In the shared repository these generated files live under `terminal/data/`, separate from the original root-level `data/` CSVs. Source values are retained as text for export and converted to numbers for chart/API responses. A changed source fingerprint or cache schema triggers a rebuild. A valid existing cache also works when the original source is unavailable.

To prepare the cache without starting a server:

```bash
python3 server.py --archive "/absolute/path/CS4973_Final_Project_Data-1.zip" --prepare-only
```

The standalone service also accepts `--port`. The development proxy expects port `8765`, so keep that port when using `npm run dev`.

The data contains **1,004,818 rows across 10 CSV files**, **1,126 companies**, and **11 sectors**. The companies and observations are simulated. The principal monthly window is January 1998 through December 2020, with December 1997 initial market-cap/benchmark records and earlier accounting history.

| Dataset | Rows | Main fields |
| --- | ---: | --- |
| `returns` | 190,901 | Monthly total return, delisting flag/reason |
| `market_cap` | 192,027 | Month-end market capitalization |
| `benchmark` | 138,500 | Month-end membership and weight |
| `benchmark_returns` | 276 | Monthly benchmark return |
| `risk_free` | 276 | Monthly risk-free return |
| `sectors` | 1,126 | Company sector and listing date |
| `fundamentals` | 68,228 | Accounting figures, fiscal date, report date |
| `estimates` | 190,901 | Forward earnings forecast and analyst count |
| `liquidity` | 190,901 | Average daily dollar trading volume |
| `alt_data` | 31,682 | Web-traffic index |

## Read the charts correctly

- **No price candles:** the archive contains monthly total returns, not open/high/low/close prices. Return-index charts compound the selected observations from a baseline of 100. They include dividends and do not represent quoted stock prices.
- **Units:** monetary fields are in **USD millions**. Returns, benchmark weights, and risk-free rates are stored as decimal fractions; the interface can display them as percentages. The risk-free rate is monthly. Web traffic is a unitless index.
- **Accounting timing:** fundamentals become available on `report_date`, not `fiscal_period_end`. The as-of control restricts observations to information available by the selected date. Fiscal dates remain visible for inspection.
- **Flows versus levels:** earnings, sales, and operating cash flow cover one quarter. Book equity and total assets are balance-sheet levels. Annualizing quarterly flows requires an explicit calculation; the raw browser preserves the original values.
- **Forecast horizon:** `earnings_forecast_12m` is aggregate expected earnings for the next twelve months in USD millions. It is not EPS or a quarterly consensus forecast.
- **Missing values:** a missing observation is not zero. Web-traffic coverage starts in 2012 and includes only part of the universe. Missing forecasts correspond to zero analyst coverage. New companies can have limited return history.
- **Delistings:** the final return includes the delisting outcome. Acquisitions, failures, and other delistings are distinct categories.
- **Anomaly flags:** flagged values remain visible. Flags help inspection; they do not automatically repair or delete accounting data.

The terminal performs data exploration and descriptive checks. It does not train signals, calculate predictive information coefficients, or run portfolio backtests. The supplied practice engine and strategy examples remain reference materials.

## Visual references

The interface follows the user’s PersonalTerminal palette and compact layout. Additional design references were [financial-ui-suite pro-terminal](https://github.com/rgourley/financial-ui-suite/blob/main/skills/financial-ui-styles/references/pro-terminal.md) and [Bloomberg-terminal-ui](https://github.com/MartinKalema/Bloomberg-terminal-ui). The implementation uses original components and the supplied course data.
