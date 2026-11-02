"""Data semantics and API contract checks against the supplied CSVs or archive."""
import csv
import io
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import DATASETS, DataStore, chart_points, column_spec, resolve_data_source


class SourceTests(unittest.TestCase):
    def test_source_precedence_and_incomplete_repository_fallback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            repository_data = root / "data"
            repository_data.mkdir()
            fallback = root / "download.zip"
            env_zip, env_directory, explicit = root / "configured.zip", root / "configured", root / "explicit"
            environment = {key: value for key, value in os.environ.items()
                           if key not in ("CS4973_DATA_ZIP", "CS4973_DATA_DIR")}
            with patch("server.ROOT", root / "terminal"), patch("server.DEFAULT_ARCHIVE", fallback), patch.dict(os.environ, environment, clear=True):
                self.assertEqual(resolve_data_source(), fallback)
                for dataset in DATASETS:
                    (repository_data / f"{dataset}.csv").touch()
                self.assertEqual(resolve_data_source(), repository_data)
                with patch.dict(os.environ, {"CS4973_DATA_DIR": str(env_directory)}):
                    self.assertEqual(resolve_data_source(), env_directory)
                    with patch.dict(os.environ, {"CS4973_DATA_ZIP": str(env_zip)}):
                        self.assertEqual(resolve_data_source(), env_zip)
                        self.assertEqual(resolve_data_source(explicit), explicit)
                (repository_data / "returns.csv").unlink()
                self.assertEqual(resolve_data_source(), fallback)


class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary_cache = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary_cache.cleanup)
        cls.store = DataStore(cache_dir=cls.temporary_cache.name)

    def test_csv_directory_matches_zip_and_detects_source_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            directory = root / "source"
            directory.mkdir()
            for dataset in DATASETS:
                with self.store.csv_stream(dataset) as source, (directory / f"{dataset}.csv").open("w", encoding="utf-8", newline="") as target:
                    shutil.copyfileobj(source, target)
            with patch.dict(os.environ, {"CS4973_DATA_ZIP": "", "CS4973_DATA_DIR": str(directory)}):
                directory_store = DataStore(cache_dir=root / "directory_cache")
            self.assertEqual(directory_store.archive, directory)
            self.assertEqual(directory_store.meta["source"]["kind"], "csv_directory")
            zip_store = self.store
            if zip_store.meta["source"]["kind"] != "zip":
                archive_path = root / "source.zip"
                with zipfile.ZipFile(archive_path, "w") as archive:
                    for dataset in DATASETS:
                        archive.write(directory / f"{dataset}.csv", f"fixture/data/{dataset}.csv")
                zip_store = DataStore(archive_path, cache_dir=root / "zip_cache")
            self.assertEqual({k: v for k, v in directory_store.meta.items() if k != "source"},
                             {k: v for k, v in zip_store.meta.items() if k != "source"})
            for dataset in DATASETS:
                self.assertEqual(directory_store.export(dataset, {}), zip_store.export(dataset, {}), dataset)
            fingerprint = directory_store.meta["source"]["sha256"]
            rates_path = directory / "risk_free.csv"
            with rates_path.open(newline="") as source:
                rates = list(csv.reader(source))
            rates[1][rates[0].index("rf")] = "0.1234567890123456789"
            with rates_path.open("w", newline="") as target:
                csv.writer(target).writerows(rates)
            refreshed = DataStore(directory, cache_dir=root / "directory_cache")
            self.assertNotEqual(refreshed.meta["source"]["sha256"], fingerprint)
            self.assertIn(b"0.1234567890123456789", refreshed.export("risk_free", {}))

    def test_complete_source_inventory(self):
        self.assertEqual(self.store.meta["totalRows"], 1_004_818)
        self.assertEqual(len(self.store.meta["datasets"]), 10)
        self.assertEqual(self.store.meta["companyCount"], 1126)
        self.assertEqual(self.store.by_id["returns"]["rowCount"], 190901)
        self.assertEqual(self.store.by_id["fundamentals"]["minDate"], "1996-02-28")

    def test_all_benchmark_returns_match_previous_month_weights(self):
        with self.store.connect() as conn:
            months = [r[0] for r in conn.execute("SELECT DISTINCT date FROM benchmark ORDER BY date")]
            expected = {r[0]: float(r[1]) for r in conn.execute("SELECT date,bench_ret FROM benchmark_returns")}
            for prior, current in zip(months, months[1:]):
                if current not in expected:
                    continue
                actual, found = conn.execute("""SELECT SUM(CAST(b.weight AS REAL)*CAST(r.ret AS REAL)),COUNT(*)
                    FROM benchmark b JOIN returns r ON r.company_id=b.company_id AND r.date=? WHERE b.date=?""", (current, prior)).fetchone()
                self.assertEqual(found, 500)
                self.assertAlmostEqual(actual, expected[current], places=12)

    def test_fundamentals_asof_uses_publication_not_fiscal_date(self):
        cutoff = "2010-03-31"
        with self.store.connect() as conn:
            unavailable = conn.execute("SELECT * FROM fundamentals WHERE fiscal_period_end<=? AND report_date>? ORDER BY report_date LIMIT 1", (cutoff, cutoff)).fetchone()
        self.assertIsNotNone(unavailable)
        result = self.store.table("fundamentals", {"company_id": unavailable["company_id"], "asof": cutoff, "limit": "1000"})
        self.assertTrue(all(r["report_date"] <= cutoff for r in result["rows"]))
        self.assertNotIn(unavailable["fiscal_period_end"], [r["fiscal_period_end"] for r in result["rows"]])
        snapshot = self.store.company(unavailable["company_id"], {"asof": cutoff})
        self.assertLessEqual(snapshot["latest"]["fundamentals"]["report_date"], cutoff)

    def test_filters_csv_export_and_numeric_sort_match(self):
        params = {"start": "2010-01-31", "end": "2010-12-31", "sector": "Information Technology", "sort": "market_cap", "direction": "desc", "limit": "1000"}
        result = self.store.table("market_cap", params)
        exported = list(csv.DictReader(io.StringIO(self.store.export("market_cap", params).decode())))
        self.assertEqual(result["total"], len(exported))
        rows = result["rows"] + self.store.table("market_cap", params | {"offset": "1000"})["rows"]
        self.assertEqual(len(rows), len(exported))
        self.assertEqual([r["company_id"] for r in rows], [r["company_id"] for r in exported])
        values = [r["market_cap"] for r in rows]
        self.assertEqual(values, sorted(values, reverse=True))
        for raw, typed in zip(exported, rows):
            self.assertEqual(float(raw["market_cap"]), typed["market_cap"])
        # Source precision must survive export without float reformatting.
        precise = self.store.export("benchmark_returns", {"start": "1998-01-31", "end": "1998-01-31"}).decode()
        self.assertIn("0.024856174648931032", precise)

    def test_index_starts_before_first_return_and_compounds(self):
        params = {"dataset": "returns", "metric": "ret", "companies": "C0001", "start": "1999-02-28", "end": "1999-05-31"}
        raw = self.store.series(params)["series"][0]["points"]
        indexed = self.store.series(params | {"transform": "index"})["series"][0]["points"]
        self.assertEqual(indexed[0], {"date": "1999-01-31", "value": 100, "source": None, "baseline": True})
        self.assertEqual(len(indexed), len(raw) + 1)
        value = 100
        for r, indexed_point in zip(raw, indexed[1:]):
            value *= 1 + r["value"]
            self.assertAlmostEqual(value, indexed_point["value"])
            self.assertEqual(r["source"], indexed_point["source"])

    def test_month_specific_membership_and_company_existence(self):
        members = self.store.companies({"asof": "2000-12-31", "benchmark_only": "1"})
        self.assertEqual(members["total"], 500)
        self.assertTrue(all(c["ipo_date"] <= "2000-12-31" for c in members["companies"]))
        self.assertAlmostEqual(sum(c["benchmark_weight"] for c in members["companies"]), 1, places=12)
        self.assertEqual(self.store.companies({"asof": "1998-12-31", "search": "C0001"})["total"], 0)

    def test_sparse_months_break_charts_without_extending_coverage(self):
        columns = [column_spec("date"), column_spec("ret")]
        rows = [{"date": "2020-01-31", "ret": "0.1"}, {"date": "2020-03-31", "ret": "0.2"}]
        raw = chart_points(rows, columns, "date", "ret", "raw")
        self.assertEqual([p["date"] for p in raw], ["2020-01-31", "2020-02-29", "2020-03-31"])
        self.assertEqual(raw[1], {"date": "2020-02-29", "value": None, "source": None, "missing": True})
        indexed = chart_points(rows, columns, "date", "ret", "index")
        self.assertAlmostEqual(indexed[1]["value"], 110)
        self.assertIsNone(indexed[-1]["value"])
        self.assertEqual(indexed[-1]["source"], {"date": "2020-03-31", "ret": .2})
        reports = [{"report_date": "2020-01-17", "earnings": "12"}, {"report_date": "2020-05-19", "earnings": "19"}]
        fundamental_points = chart_points(reports, [column_spec("report_date"), column_spec("earnings")], "report_date", "earnings", "raw")
        self.assertEqual(len(fundamental_points), 2)

    def test_sector_returns_reconstruct_benchmark_with_prior_sector_weights(self):
        overview = self.store.overview({"asof": "2020-12-31"})
        with self.store.connect() as conn:
            previous_weights = dict(conn.execute("SELECT s.sector,SUM(CAST(b.weight AS REAL)) FROM benchmark b JOIN sectors s ON s.company_id=b.company_id WHERE b.date='2020-11-30' GROUP BY s.sector"))
        reconstructed = sum(previous_weights[s["sector"]] * s["ret"] for s in overview["sectors"])
        self.assertAlmostEqual(reconstructed, overview["latestBenchmarkReturn"], places=12)
        self.assertTrue(all(s["ret"] is None for s in self.store.overview({"asof": "1997-12-31"})["sectors"]))

    def test_invalid_columns_dates_and_transform_are_rejected(self):
        for params in ({"sort": "date; DROP TABLE returns"}, {"direction": "desc; SELECT 1"}, {"asof": "tomorrow"}, {"start": "2020-01-31", "end": "2000-01-31"}):
            with self.assertRaises(ValueError):
                self.store.table("returns", params)
        with self.assertRaises(ValueError):
            self.store.table("returns; SELECT 1", {})
        with self.assertRaises(ValueError):
            self.store.series({"dataset": "market_cap", "metric": "market_cap", "companies": "C0001", "transform": "index"})
        self.assertEqual(self.store.table("returns", {"search": "' OR 1=1 --"})["total"], 0)

    def test_missing_values_remain_null_and_quality_matches_source(self):
        quality = self.store.quality()
        self.assertEqual(quality["duplicateKeys"], 0)
        fundamentals = next(d for d in quality["datasets"] if d["id"] == "fundamentals")
        self.assertEqual(fundamentals["missingNumeric"], 9215)
        self.assertEqual(quality["estimates"]["coverageMismatches"], 0)
        self.assertEqual(quality["anomalyCounts"], {"sales": 24, "total_assets": 24})
        with self.store.connect() as conn:
            missing = conn.execute("SELECT company_id,date FROM estimates WHERE earnings_forecast_12m IS NULL LIMIT 1").fetchone()
        result = self.store.table("estimates", {"company_id": missing["company_id"], "start": missing["date"], "end": missing["date"]})
        self.assertIsNone(result["rows"][0]["earnings_forecast_12m"])
        self.assertEqual(result["rows"][0]["n_analysts"], 0)


if __name__ == "__main__":
    unittest.main()
