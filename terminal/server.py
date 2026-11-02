#!/usr/bin/env python3
"""Read-only local API for the supplied CS4973 data. Python standard library only."""
from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sqlite3
import statistics
import threading
from datetime import date, timedelta
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit
import zipfile

ROOT = Path(__file__).resolve().parent
DEFAULT_ARCHIVE = Path.home() / "Downloads" / "CS4973_Final_Project_Data-1.zip"
CACHE_VERSION = 1
DATE_KEYS = {"date", "ipo_date", "fiscal_period_end", "report_date"}
TEXT_KEYS = {"company_id", "sector", "delist_reason"}
INTEGER_KEYS = {"delist_flag", "n_analysts"}
LABELS = {
    "company_id": "Company ID", "date": "Month end", "ret": "Monthly total return",
    "delist_flag": "Delisting flag", "delist_reason": "Delisting reason",
    "market_cap": "Market capitalization", "weight": "Benchmark weight",
    "bench_ret": "Benchmark monthly return", "rf": "Monthly risk-free return",
    "sector": "Sector", "ipo_date": "Listing date", "fiscal_period_end": "Fiscal period end",
    "report_date": "Publication date", "book_equity": "Book equity", "earnings": "Quarterly earnings",
    "sales": "Quarterly sales", "total_assets": "Total assets", "operating_cash_flow": "Quarterly operating cash flow",
    "earnings_forecast_12m": "Forward 12-month earnings", "n_analysts": "Analyst count",
    "adv_usd_m": "Average daily dollar volume", "web_traffic_index": "Web-traffic index",
}
UNITS = {
    "ret": "decimal return", "bench_ret": "decimal return", "rf": "decimal monthly rate",
    "weight": "decimal weight", "market_cap": "$ millions", "book_equity": "$ millions",
    "earnings": "$ millions / quarter", "sales": "$ millions / quarter", "total_assets": "$ millions",
    "operating_cash_flow": "$ millions / quarter", "earnings_forecast_12m": "$ millions / next 12 months",
    "adv_usd_m": "$ millions / day", "n_analysts": "analysts", "web_traffic_index": "index",
    "delist_flag": "0 or 1",
}
DATASETS = {
    "returns": ("Monthly returns", "Monthly total returns including dividends and final delisting returns. No OHLC prices are supplied.", "date", "ret"),
    "market_cap": ("Market capitalization", "Company market capitalization at month end, in millions of US dollars.", "date", "market_cap"),
    "benchmark": ("Benchmark holdings", "The 500 benchmark members and their weights at month end. These weights earn the next month's return.", "date", "weight"),
    "benchmark_returns": ("Benchmark returns", "Monthly total benchmark returns, reproduced from previous-month weights.", "date", "bench_ret"),
    "sectors": ("Company universe", "Company identifiers, sectors and first listing dates. These are simulated companies, not real tickers.", "ipo_date", None),
    "fundamentals": ("Quarterly fundamentals", "Accounting observations become available on publication date. Earnings, sales and cash flow are quarterly flows; equity and assets are levels.", "report_date", "earnings"),
    "estimates": ("Analyst estimates", "Rolling 12-month earnings forecasts in millions, and analyst counts. Missing forecasts correspond to zero coverage.", "date", "earnings_forecast_12m"),
    "liquidity": ("Trading liquidity", "Average daily dollar trading volume in millions. This is dollar volume, not share volume.", "date", "adv_usd_m"),
    "alt_data": ("Web traffic", "Positive web-traffic index for a subset of companies from 2012. An absent row means not covered, not zero.", "date", "web_traffic_index"),
    "risk_free": ("Risk-free rates", "Risk-free returns expressed as monthly decimal rates, not annual yields.", "date", "rf"),
}


def column_spec(key):
    kind = "date" if key in DATE_KEYS else "string" if key in TEXT_KEYS else "integer" if key in INTEGER_KEYS else "number"
    return {"key": key, "label": LABELS.get(key, key.replace("_", " ").title()), "type": kind, "unit": UNITS.get(key, "")}


def resolve_data_source(explicit=None):
    """Use an explicit source, configured source, repository CSVs, then Downloads."""
    configured = explicit or os.environ.get("CS4973_DATA_ZIP") or os.environ.get("CS4973_DATA_DIR")
    if configured:
        return Path(configured).expanduser().resolve()
    repository_data = ROOT.parent / "data"
    if all((repository_data / f"{dataset}.csv").is_file() for dataset in DATASETS):
        return repository_data.resolve()
    return DEFAULT_ARCHIVE.expanduser().resolve()


def clean_date(value, field="date"):
    if not value:
        return None
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError()
        return value
    except (ValueError, TypeError):
        raise ValueError(f"{field} must be an ISO date (YYYY-MM-DD)")


def typed_row(row, columns):
    result = {}
    for spec in columns:
        value = row[spec["key"]]
        if value is not None and spec["type"] in ("number", "integer"):
            value = int(value) if spec["type"] == "integer" else float(value)
            if isinstance(value, float) and not math.isfinite(value):
                value = None
        result[spec["key"]] = value
    return result


def next_month_end(value):
    current = date.fromisoformat(value)
    year = current.year + (current.month == 12)
    month = 1 if current.month == 12 else current.month + 1
    return date(year, month, calendar.monthrange(year, month)[1]).isoformat()


def chart_points(rows, columns, date_column, metric, transform):
    """Keep absent monthly observations visible without inventing endpoint coverage."""
    points = []
    index = 100.0
    index_valid = True
    previous_observation = None
    for row in rows:
        source = typed_row(row, columns)
        current_date = source[date_column]
        if date_column == "date" and previous_observation is not None:
            missing_date = next_month_end(previous_observation)
            while missing_date < current_date:
                points.append({"date": missing_date, "value": None, "source": None, "missing": True})
                # An unknown monthly return also makes the subsequent compounded level unknown.
                if transform == "index":
                    index_valid = False
                missing_date = next_month_end(missing_date)
        value = source[metric]
        if transform == "index":
            if previous_observation is None:
                first = date.fromisoformat(current_date)
                prior = first.replace(day=1) - timedelta(days=1)
                points.append({"date": prior.isoformat(), "value": 100, "source": None, "baseline": True})
            if value is None:
                index_valid = False
            if index_valid:
                index *= 1 + value
            value = index if index_valid else None
        points.append({"date": current_date, "value": value, "source": source})
        previous_observation = current_date
    return points


class DataStore:
    def __init__(self, archive=None, cache_dir=None):
        # Keep the archive argument for callers using the original ZIP interface.
        self.archive = resolve_data_source(archive)
        self.cache_dir = Path(cache_dir or ROOT / "data")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.cache_dir / "explorer.sqlite3"
        self.meta_path = self.cache_dir / "metadata.json"
        self._quality_lock = threading.Lock()
        self._quality = None
        self._initialize()
        self.by_id = {item["id"]: item for item in self.meta["datasets"]}

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def csv_stream(self, dataset):
        if self.archive.is_dir():
            with (self.archive / f"{dataset}.csv").open(encoding="utf-8-sig", newline="") as stream:
                yield stream
        else:
            with zipfile.ZipFile(self.archive) as archive:
                candidates = [name for name in archive.namelist()
                              if name.endswith(f"/data/{dataset}.csv") and not name.startswith("__MACOSX/")]
                if len(candidates) != 1:
                    raise ValueError(f"Expected one {dataset}.csv in the supplied ZIP")
                with io.TextIOWrapper(archive.open(candidates[0]), encoding="utf-8-sig", newline="") as stream:
                    yield stream

    def source_fingerprint(self):
        if self.archive.is_file():
            return hashlib.sha256(self.archive.read_bytes()).hexdigest(), "zip"
        digest = hashlib.sha256()
        for dataset in DATASETS:
            path = self.archive / f"{dataset}.csv"
            if not path.is_file():
                raise FileNotFoundError(f"Data directory is missing {path.name}: {self.archive}")
            digest.update(path.name.encode("utf-8") + b"\0")
            digest.update(path.stat().st_size.to_bytes(8, "big"))
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(128 * 1024), b""):
                    digest.update(chunk)
        return digest.hexdigest(), "csv_directory"

    def _initialize(self):
        if not self.archive.is_file() and not self.archive.is_dir():
            if self.db_path.is_file() and self.meta_path.is_file():
                self.meta = json.loads(self.meta_path.read_text())
                if self.meta.get("cacheVersion") == CACHE_VERSION:
                    return
            raise FileNotFoundError(f"Data source not found: {self.archive}. Pass --data CSV_DIRECTORY or --archive ZIP_PATH, or set CS4973_DATA_DIR / CS4973_DATA_ZIP.")
        sha, source_kind = self.source_fingerprint()
        if self.db_path.is_file() and self.meta_path.is_file():
            existing = json.loads(self.meta_path.read_text())
            if (existing.get("cacheVersion") == CACHE_VERSION
                    and existing.get("source", {}).get("sha256") == sha
                    and existing.get("source", {}).get("kind") == source_kind):
                self.meta = existing
                return
        staging = self.cache_dir / "explorer.loading.sqlite3"
        staging.unlink(missing_ok=True)
        conn = sqlite3.connect(staging)
        conn.execute("PRAGMA journal_mode=OFF")
        conn.execute("PRAGMA synchronous=OFF")
        metadata = []
        try:
            for dataset, (name, description, date_col, default) in DATASETS.items():
                with self.csv_stream(dataset) as stream:
                    reader = csv.reader(stream)
                    keys = next(reader)
                    if any(not key.replace("_", "").isalnum() for key in keys):
                        raise ValueError("Unsupported CSV column name")
                    columns = [column_spec(key) for key in keys]
                    # TEXT retains source decimal precision for round-trip export.
                    conn.execute(f'CREATE TABLE "{dataset}" ({", ".join(chr(34)+key+chr(34)+" TEXT" for key in keys)})')
                    insert = f'INSERT INTO "{dataset}" VALUES ({",".join("?" for _ in keys)})'
                    conn.executemany(insert, ([v if v != "" else None for v in row] for row in reader))
                conn.execute(f'CREATE INDEX "idx_{dataset}_date" ON "{dataset}" ("{date_col}")')
                if "company_id" in keys:
                    conn.execute(f'CREATE INDEX "idx_{dataset}_company_date" ON "{dataset}" (company_id, "{date_col}")')
                count, lo, hi = conn.execute(f'SELECT COUNT(*), MIN("{date_col}"), MAX("{date_col}") FROM "{dataset}"').fetchone()
                company_count = conn.execute(f'SELECT COUNT(DISTINCT company_id) FROM "{dataset}"').fetchone()[0] if "company_id" in keys else None
                metadata.append({"id": dataset, "name": name, "description": description, "source": f"{dataset}.csv", "rowCount": count,
                                 "companyCount": company_count, "dateColumn": date_col, "minDate": lo, "maxDate": hi, "columns": columns,
                                 "metrics": [c["key"] for c in columns if c["type"] in ("number", "integer")], "defaultMetric": default})
            conn.commit()
            sectors = [r[0] for r in conn.execute("SELECT DISTINCT sector FROM sectors ORDER BY sector")]
            companies = conn.execute("SELECT COUNT(*) FROM sectors").fetchone()[0]
            self.meta = {"cacheVersion": CACHE_VERSION, "datasets": metadata, "totalRows": sum(m["rowCount"] for m in metadata),
                         "companyCount": companies, "sectors": sectors, "minDate": "1998-01-31", "maxDate": "2020-12-31",
                         "fullMinDate": min(m["minDate"] for m in metadata),
                         "source": {"filename": self.archive.name, "sha256": sha, "kind": source_kind,
                                    "sha256Scope": "archive bytes" if source_kind == "zip" else "ordered CSV filenames, byte lengths, and contents",
                                    "simulated": True, "frequency": "monthly",
                                    "notes": "Original CSV values are preserved. No price or OHLC observations are supplied. Earlier initial weights and fundamental history are retained."}}
            conn.close()
            staging.replace(self.db_path)
            self.meta_path.write_text(json.dumps(self.meta, indent=2) + "\n")
        except Exception:
            conn.close()
            staging.unlink(missing_ok=True)
            raise

    def dataset(self, dataset):
        if dataset not in self.by_id:
            raise ValueError("Unknown dataset")
        return self.by_id[dataset]

    def resolve_asof(self, params, default=True):
        return clean_date(params.get("asof"), "asof") or (self.meta["maxDate"] if default else None)

    def where(self, dataset, params):
        spec = self.dataset(dataset)
        names = [c["key"] for c in spec["columns"]]
        clauses, values = [], []
        dc = spec["dateColumn"]
        start = clean_date(params.get("start"), "start")
        end = clean_date(params.get("end"), "end")
        asof = self.resolve_asof(params, False)
        if start and end and start > end:
            raise ValueError("Start date must not follow end date")
        for operand, value in ((">=", start), ("<=", end), ("<=", asof)):
            if value:
                clauses.append(f'd."{dc}" {operand} ?')
                values.append(value)
        has_company = "company_id" in names
        if params.get("company_id") and has_company:
            clauses.append("d.company_id = ?")
            values.append(params["company_id"])
        if has_company and params.get("sector"):
            clauses.append("d.company_id IN (SELECT company_id FROM sectors WHERE sector = ?)")
            values.append(params["sector"])
        if has_company and asof:
            clauses.append("d.company_id IN (SELECT company_id FROM sectors WHERE ipo_date <= ?)")
            values.append(asof)
        if has_company and params.get("benchmark_only") in ("1", "true", True):
            membership_date = asof or end or self.meta["maxDate"]
            clauses.append("d.company_id IN (SELECT company_id FROM benchmark WHERE date = (SELECT MAX(date) FROM benchmark WHERE date <= ?))")
            values.append(membership_date)
        if params.get("search"):
            query = params["search"][:200]
            clauses.append("(" + " OR ".join(f'COALESCE(d."{key}", \'\') LIKE ? ESCAPE \'\\\'' for key in names) + ")")
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            values.extend([f"%{escaped}%"] * len(names))
        return " WHERE " + " AND ".join(clauses) if clauses else "", values

    def order(self, dataset, params):
        spec = self.dataset(dataset)
        key = params.get("sort") or spec["dateColumn"]
        columns = {c["key"]: c for c in spec["columns"]}
        if key not in columns:
            raise ValueError("Invalid sort column")
        direction = params.get("direction", "desc").lower()
        if direction not in ("asc", "desc"):
            raise ValueError("Sort direction must be asc or desc")
        expression = f'CAST(d."{key}" AS REAL)' if columns[key]["type"] in ("number", "integer") else f'd."{key}"'
        secondary = ", d.company_id ASC" if "company_id" in columns and key != "company_id" else ""
        return f' ORDER BY (d."{key}" IS NULL), {expression} {direction.upper()}{secondary}, d.rowid ASC'

    def table(self, dataset, params):
        spec = self.dataset(dataset)
        where, values = self.where(dataset, params)
        order = self.order(dataset, params)
        try:
            limit = min(1000, max(1, int(params.get("limit", 100))))
            offset = max(0, int(params.get("offset", 0)))
        except (ValueError, TypeError):
            raise ValueError("Limit and offset must be integers")
        with self.connect() as conn:
            total = conn.execute(f'SELECT COUNT(*) FROM "{dataset}" d{where}', values).fetchone()[0]
            rows = conn.execute(f'SELECT d.* FROM "{dataset}" d{where}{order} LIMIT ? OFFSET ?', [*values, limit, offset]).fetchall()
        return {"dataset": dataset, "columns": spec["columns"], "rows": [typed_row(r, spec["columns"]) for r in rows], "total": total,
                "offset": offset, "limit": limit, "totalUnfiltered": spec["rowCount"],
                "filterNote": "Company and sector filters do not apply to this market-wide series." if not spec["companyCount"] and any(params.get(k) for k in ("company_id", "sector", "benchmark_only")) else None}

    def export(self, dataset, params):
        spec = self.dataset(dataset)
        where, values = self.where(dataset, params)
        order = self.order(dataset, params)
        out = io.StringIO(newline="")
        writer = csv.writer(out)
        keys = [c["key"] for c in spec["columns"]]
        writer.writerow(keys)
        with self.connect() as conn:
            for row in conn.execute(f'SELECT d.* FROM "{dataset}" d{where}{order}', values):
                writer.writerow([row[k] for k in keys])
        return out.getvalue().encode("utf-8")

    def companies(self, params):
        asof = self.resolve_asof(params)
        where = ["s.ipo_date <= ?"]
        values = [asof]
        if params.get("sector"):
            where.append("s.sector = ?")
            values.append(params["sector"])
        if params.get("search"):
            where.append("(s.company_id LIKE ? OR s.sector LIKE ?)")
            values.extend([f"%{params['search'][:100]}%"] * 2)
        if params.get("benchmark_only") in ("1", "true", True):
            where.append("b.weight IS NOT NULL")
        with self.connect() as conn:
            month = conn.execute("SELECT MAX(date) FROM benchmark WHERE date <= ?", (asof,)).fetchone()[0]
            rows = conn.execute("""SELECT s.*, b.weight AS benchmark_weight,
                (SELECT market_cap FROM market_cap m WHERE m.company_id=s.company_id AND m.date<=? ORDER BY m.date DESC LIMIT 1) AS market_cap,
                (SELECT ret FROM returns r WHERE r.company_id=s.company_id AND r.date<=? ORDER BY r.date DESC LIMIT 1) AS ret,
                (SELECT date FROM returns r WHERE r.company_id=s.company_id AND r.date<=? ORDER BY r.date DESC LIMIT 1) AS last_return_date
                FROM sectors s LEFT JOIN benchmark b ON b.company_id=s.company_id AND b.date=?
                WHERE """ + " AND ".join(where) + " ORDER BY s.company_id", [asof, asof, asof, month, *values]).fetchall()
        columns = self.by_id["sectors"]["columns"] + [column_spec("weight") | {"key": "benchmark_weight"}, column_spec("market_cap"), column_spec("ret"), {"key": "last_return_date", "type": "date"}]
        return {"companies": [typed_row(row, columns) for row in rows], "total": len(rows), "asof": asof, "membershipDate": month}

    def company(self, company_id, params):
        asof = self.resolve_asof(params)
        with self.connect() as conn:
            company = conn.execute("SELECT * FROM sectors WHERE company_id=? AND ipo_date<=?", (company_id, asof)).fetchone()
            if company is None:
                raise ValueError("Company not found or not yet listed as of the selected date")
            result = dict(company) | {"asof": asof, "latest": {}, "counts": {}, "delisting": None}
            for dataset, spec in self.by_id.items():
                if not spec["companyCount"]:
                    continue
                dc = spec["dateColumn"]
                result["counts"][dataset] = conn.execute(f'SELECT COUNT(*) FROM "{dataset}" WHERE company_id=? AND "{dc}"<=?', (company_id, asof)).fetchone()[0]
                latest = conn.execute(f'SELECT * FROM "{dataset}" WHERE company_id=? AND "{dc}"<=? ORDER BY "{dc}" DESC LIMIT 1', (company_id, asof)).fetchone()
                result["latest"][dataset] = typed_row(latest, spec["columns"]) if latest else None
            dl = conn.execute("SELECT * FROM returns WHERE company_id=? AND date<=? AND delist_flag='1'", (company_id, asof)).fetchone()
            if dl:
                result["delisting"] = typed_row(dl, self.by_id["returns"]["columns"])
            benchmark_date = conn.execute("SELECT MAX(date) FROM benchmark WHERE date<=?", (asof,)).fetchone()[0]
            current = conn.execute("SELECT * FROM benchmark WHERE company_id=? AND date=?", (company_id, benchmark_date)).fetchone()
            result["benchmarkWeight"] = float(current["weight"]) if current else 0
            result["benchmarkDate"] = benchmark_date
        return result

    def series(self, params):
        dataset = params.get("dataset", "returns")
        spec = self.dataset(dataset)
        metric = params.get("metric") or spec["defaultMetric"]
        if metric not in spec["metrics"]:
            raise ValueError("Metric must be a numeric column in the selected dataset")
        transform = params.get("transform", "raw")
        if transform not in ("raw", "index"):
            raise ValueError("Unknown series transformation")
        if transform == "index" and not (dataset == "returns" and metric == "ret" or dataset == "benchmark_returns" and metric == "bench_ret" or dataset == "risk_free" and metric == "rf"):
            raise ValueError("An index can only be calculated from a return series")
        ids = list(dict.fromkeys(filter(None, (params.get("companies") or params.get("company_id") or "").split(","))))
        if spec["companyCount"] and not ids:
            raise ValueError("Select at least one company for this dataset")
        if len(ids) > 12:
            raise ValueError("Compare at most 12 companies at a time")
        groups = ids if spec["companyCount"] else [dataset]
        output = []
        with self.connect() as conn:
            for company_id in groups:
                filtered = dict(params)
                if spec["companyCount"]:
                    filtered["company_id"] = company_id
                where, values = self.where(dataset, filtered)
                dc = spec["dateColumn"]
                rows = conn.execute(f'SELECT d.* FROM "{dataset}" d{where} ORDER BY d."{dc}", d.rowid', values).fetchall()
                points = chart_points(rows, spec["columns"], dc, metric, transform)
                output.append({"id": company_id, "name": company_id if spec["companyCount"] else spec["name"], "points": points})
        unit = "index, start = 100" if transform == "index" else UNITS.get(metric, "")
        return {"dataset": dataset, "metric": metric, "series": output, "unit": unit, "transform": transform, "description": spec["description"],
                "note": "Compounded monthly total returns, starting at 100 before the first included return. This is not a share-price series." if transform == "index" else None}

    def overview(self, params):
        asof = self.resolve_asof(params)
        with self.connect() as conn:
            month = conn.execute("SELECT MAX(date) FROM benchmark WHERE date<=?", (asof,)).fetchone()[0]
            benchmark = [{"date": row[0], "value": float(row[1])} for row in conn.execute("SELECT date,bench_ret FROM benchmark_returns WHERE date<=? ORDER BY date", (asof,))]
            rf = [{"date": row[0], "value": float(row[1])} for row in conn.execute("SELECT date,rf FROM risk_free WHERE date<=? ORDER BY date", (asof,))]
            sectors = [dict(row) for row in conn.execute("SELECT s.sector,COUNT(*) AS count,SUM(CAST(b.weight AS REAL)) AS weight FROM benchmark b JOIN sectors s ON s.company_id=b.company_id WHERE b.date=? GROUP BY s.sector ORDER BY weight DESC", (month,))]
            prior_month = conn.execute("SELECT MAX(date) FROM benchmark WHERE date<?", (month,)).fetchone()[0] if month else None
            sector_returns = {}
            if prior_month:
                sector_returns = {row["sector"]: row["ret"] for row in conn.execute("""SELECT s.sector,
                    CASE WHEN COUNT(r.ret)=COUNT(*) THEN
                    SUM(CAST(b.weight AS REAL)*CAST(r.ret AS REAL))/SUM(CAST(b.weight AS REAL)) ELSE NULL END AS ret
                    FROM benchmark b JOIN sectors s ON s.company_id=b.company_id
                    LEFT JOIN returns r ON r.company_id=b.company_id AND r.date=?
                    WHERE b.date=? GROUP BY s.sector""", (month, prior_month))}
            for item in sectors:
                item["ret"] = sector_returns.get(item["sector"])
            total_companies = conn.execute("SELECT COUNT(*) FROM sectors WHERE ipo_date<=?", (asof,)).fetchone()[0]
            active = conn.execute("SELECT COUNT(*) FROM market_cap WHERE date=?", (month,)).fetchone()[0]
            members = conn.execute("SELECT COUNT(*) FROM benchmark WHERE date=?", (month,)).fetchone()[0]
            delistings = [dict(row) for row in conn.execute("SELECT delist_reason AS reason,COUNT(*) AS count FROM returns WHERE date<=? AND delist_flag='1' GROUP BY delist_reason ORDER BY count DESC", (asof,))]
            coverage = []
            for dataset in ("returns", "market_cap", "fundamentals", "estimates", "liquidity", "alt_data"):
                if dataset == "fundamentals":
                    count = conn.execute("SELECT COUNT(DISTINCT f.company_id) FROM fundamentals f JOIN benchmark b ON f.company_id=b.company_id AND b.date=? WHERE f.report_date<=?", (month, asof)).fetchone()[0]
                else:
                    metric_condition = " AND d.earnings_forecast_12m IS NOT NULL" if dataset == "estimates" else ""
                    count = conn.execute(f'SELECT COUNT(DISTINCT d.company_id) FROM "{dataset}" d JOIN benchmark b ON b.company_id=d.company_id AND b.date=? WHERE d.date=?{metric_condition}', (month, month)).fetchone()[0]
                coverage.append({"dataset": dataset, "count": count, "total": members})
            total_rows = sum(conn.execute(f'SELECT COUNT(*) FROM "{ds}" WHERE "{spec["dateColumn"]}"<=?', (asof,)).fetchone()[0] for ds, spec in self.by_id.items())
        return {"asof": asof, "month": month, "benchmark": benchmark, "riskFree": rf, "sectors": sectors,
                "counts": {"companies": total_companies, "activeCompanies": active, "benchmarkMembers": members, "sectors": len(sectors), "rows": total_rows, "datasets": len(DATASETS), "months": len(benchmark)},
                "latestBenchmarkReturn": benchmark[-1]["value"] if benchmark else None, "coverage": coverage, "delistings": delistings,
                "sectorReturnBasis": "Current-month company returns weighted by previous-month benchmark weights, normalized within each sector. Sector counts and weights describe the current month.",
                "note": "Benchmark, risk-free and sector returns are monthly decimal returns. Sector returns use previous-month benchmark weights normalized within sector. Fundamental coverage means at least one published report; estimates coverage requires a non-missing forecast."}

    def quality(self):
        with self._quality_lock:
            if self._quality is not None:
                return self._quality
            tables = []
            with self.connect() as conn:
                for dataset, spec in self.by_id.items():
                    keys = [c["key"] for c in spec["columns"]]
                    missing = {key: conn.execute(f'SELECT COUNT(*) FROM "{dataset}" WHERE "{key}" IS NULL').fetchone()[0] for key in keys}
                    unique_keys = ["company_id"] if dataset == "sectors" else ["company_id", "fiscal_period_end"] if dataset == "fundamentals" else ["company_id", "date"] if "company_id" in keys else ["date"]
                    key_sql = ",".join(f'"{k}"' for k in unique_keys)
                    duplicates = conn.execute(f'SELECT COALESCE(SUM(n-1),0) FROM (SELECT COUNT(*) AS n FROM "{dataset}" GROUP BY {key_sql} HAVING COUNT(*)>1)').fetchone()[0]
                    numeric_missing = sum(missing[c["key"]] for c in spec["columns"] if c["type"] in ("number", "integer"))
                    tables.append({"id": dataset, "name": spec["name"], "rowCount": spec["rowCount"], "missing": missing,
                                   "missingNumeric": numeric_missing, "duplicates": duplicates, "minDate": spec["minDate"], "maxDate": spec["maxDate"]})
                lag_values = [int(row[0]) for row in conn.execute("SELECT julianday(report_date)-julianday(fiscal_period_end) FROM fundamentals")]
                anomalies = []
                anomaly_counts = {}
                for field in ("sales", "total_assets"):
                    anomaly_counts[field] = conn.execute(f'SELECT COUNT(*) FROM fundamentals WHERE CAST("{field}" AS REAL)<0').fetchone()[0]
                    for row in conn.execute(f'SELECT * FROM fundamentals WHERE CAST("{field}" AS REAL)<0 ORDER BY report_date LIMIT 12'):
                        anomalies.append({"type": f"Negative {LABELS[field].lower()}", "field": field, "row": typed_row(row, self.by_id["fundamentals"]["columns"])})
                delistings = [dict(row) for row in conn.execute("SELECT delist_reason AS reason,COUNT(*) AS count FROM returns WHERE delist_flag='1' GROUP BY delist_reason ORDER BY count DESC")]
                early_failures = conn.execute("SELECT COUNT(*) FROM returns WHERE delist_reason='failure' AND date<='2000-12-31'").fetchone()[0]
                benchmark_rows = conn.execute("SELECT date,COUNT(*) AS members,SUM(CAST(weight AS REAL)) AS total FROM benchmark GROUP BY date").fetchall()
                forecast_missing = conn.execute("SELECT COUNT(*) FROM estimates WHERE earnings_forecast_12m IS NULL").fetchone()[0]
                forecast_mismatch = conn.execute("SELECT COUNT(*) FROM estimates WHERE (earnings_forecast_12m IS NULL) != (CAST(n_analysts AS INTEGER)=0)").fetchone()[0]
            self._quality = {"datasets": tables, "totalRows": self.meta["totalRows"], "missingNumeric": sum(t["missingNumeric"] for t in tables),
                             "duplicateKeys": sum(t["duplicates"] for t in tables), "anomalies": anomalies, "anomalyCounts": anomaly_counts,
                             "reportLag": {"min": min(lag_values), "median": statistics.median(lag_values), "max": max(lag_values), "unit": "days"},
                             "benchmark": {"minMembers": min(r["members"] for r in benchmark_rows), "maxMembers": max(r["members"] for r in benchmark_rows), "maxWeightSumError": max(abs(r["total"] - 1) for r in benchmark_rows)},
                             "estimates": {"missingForecasts": forecast_missing, "coverageMismatches": forecast_mismatch},
                             "delistings": delistings, "failuresBefore2001": early_failures,
                             "notes": ["Blank delisting reasons on ordinary return rows are expected.", "Absent web-traffic company-month rows mean not covered.", "Anomaly flags do not change or repair source values.", "Negative earnings or cash flow can be economically meaningful.", "Quality statistics describe the full released archive, including the validation period; no predictive tests were run."]}
            return self._quality


class Handler(SimpleHTTPRequestHandler):
    store: DataStore

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "dist"), **kwargs)

    def send_json(self, value, status=200):
        payload = json.dumps(value, allow_nan=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        request = urlsplit(self.path)
        path = unquote(request.path).rstrip("/")
        if not path.startswith("/api/"):
            if not (ROOT / "dist" / "index.html").is_file():
                self.send_json({"error": "Frontend is not built yet. Run npm run build, or use the frontend development server."}, 503)
                return
            if path and not (ROOT / "dist" / path.lstrip("/")).is_file() and "." not in path.rsplit("/", 1)[-1]:
                self.path = "/index.html"
            return super().do_GET()
        params = {key: values[-1] for key, values in parse_qs(request.query).items()}
        try:
            if path == "/api/meta":
                result = self.store.meta
            elif path == "/api/companies":
                result = self.store.companies(params)
            elif path.startswith("/api/company/"):
                result = self.store.company(path.rsplit("/", 1)[-1], params)
            elif path.startswith("/api/table/"):
                result = self.store.table(path.rsplit("/", 1)[-1], params)
            elif path.startswith("/api/export/"):
                dataset = path.rsplit("/", 1)[-1]
                payload = self.store.export(dataset, params)
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{dataset}-filtered.csv"')
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            elif path == "/api/series":
                result = self.store.series(params)
            elif path == "/api/overview":
                result = self.store.overview(params)
            elif path == "/api/quality":
                result = self.store.quality()
            elif path == "/api/health":
                result = {"status": "ok", "rows": self.store.meta["totalRows"]}
            else:
                self.send_json({"error": "Unknown API endpoint"}, 404)
                return
            self.send_json(result)
        except ValueError as exc:
            self.send_json({"error": str(exc)}, 400)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            print(f"Request failed: {type(exc).__name__}: {exc}", flush=True)
            self.send_json({"error": "The data request could not be completed."}, 500)

    def do_POST(self):
        self.send_json({"error": "This data explorer is read-only."}, 405)

    do_PUT = do_POST
    do_DELETE = do_POST


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--archive", help="Path to the supplied data ZIP")
    source.add_argument("--data", help="Directory containing the ten source CSV files")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    print("Loading CS4973 data…", flush=True)
    Handler.store = DataStore(args.data or args.archive)
    print(f"Loaded {Handler.store.meta['totalRows']:,} rows across {len(DATASETS)} datasets.", flush=True)
    if args.prepare_only:
        return
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Local: http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
