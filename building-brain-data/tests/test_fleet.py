import csv
import gzip
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from prepare import sha256
from prepare_fleet import meter_hours, prepare_fleet, reading, select_buildings


class FleetTests(unittest.TestCase):
    def fixture(self, path, buildings=1000, hours=200, missing=False):
        with path.open("w", newline="") as target:
            writer = csv.writer(target)
            writer.writerow(["timestamp", *[f"building_{index:04d}" for index in range(buildings)]])
            for hour in range(hours):
                values = ["1"] * buildings
                if missing and hour < 20:
                    values[0] = ""
                writer.writerow([str(datetime(2016, 1, 1) + timedelta(hours=hour)), *values])

    def test_exact_thousand_unique_buildings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "meter.csv"
            self.fixture(path)
            metadata = {f"building_{index:04d}": {"electricity": "Yes"} for index in range(1000)}
            selected, observed, positive, hours, eligible = select_buildings(
                path, metadata, 1000, datetime(2016, 1, 1), datetime(2016, 1, 1) + timedelta(hours=200))
            self.assertEqual(len(set(selected)), 1000)
            self.assertEqual((hours, eligible), (200, 1000))

    def test_quality_gate_does_not_fill_shortfall(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "meter.csv"
            self.fixture(path, buildings=2, missing=True)
            metadata = {f"building_{index:04d}": {"electricity": "Yes"} for index in range(2)}
            with self.assertRaisesRegex(ValueError, "Only 1 buildings"):
                select_buildings(path, metadata, 2, datetime(2016, 1, 1),
                                 datetime(2016, 1, 1) + timedelta(hours=200))

    def test_missing_timestamp_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "meter.csv"
            path.write_text("timestamp,building\n2016-01-01 00:00:00,1\n2016-01-01 02:00:00,2\n")
            with self.assertRaises(ValueError):
                list(meter_hours(path, datetime(2016, 1, 1), datetime(2016, 1, 1, 3)))

    def test_invalid_and_negative_not_imputed(self):
        for value in ["nan", "inf", "oops", "-2", ""]:
            prepared, quality = reading(value)
            self.assertEqual(prepared, "")
            self.assertNotEqual(quality, "ok")
        self.assertEqual(reading("0"), (0.0, "ok"))

    def test_prepared_files_and_checksums(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            meter = data / "electricity_cleaned.csv"
            self.fixture(meter, buildings=2)
            metadata = data / "metadata.csv"
            metadata.write_text("building_id,electricity,timezone,primaryspaceusage,site_id\n"
                                "building_0000,Yes,UTC,Education,Site\n"
                                "building_0001,Yes,UTC,Education,Site\n")
            licence = data / "LICENSE"
            licence.write_text("fixture")
            manifest = {"revision": "fixture", "citation": "fixture", "assets": [
                {"file": path.name, "sha256": sha256(path)} for path in [meter, metadata, licence]]}
            (data / "fleet_source_manifest.json").write_text(json.dumps(manifest))
            output = data / "prepared"
            report = prepare_fleet(data, output, 2, datetime(2016, 1, 1),
                                   datetime(2016, 1, 1) + timedelta(hours=200),
                                   datetime(2016, 1, 1) + timedelta(hours=180))
            self.assertEqual(report["observed_readings"], 400)
            self.assertEqual(report["building_hour_slots"], 400)
            with gzip.open(output / "bdg2_electricity_2_buildings.csv.gz", "rt") as source:
                self.assertEqual(len(list(csv.reader(source))), 201)
            for name, artifact in report["artifacts"].items():
                self.assertEqual(sha256(output / name), artifact["sha256"])

    def test_future_data_not_used_for_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "meter.csv"
            self.fixture(path, buildings=2)
            with path.open("a") as target:
                target.write("2016-01-09 08:00:00,,999999\n")
            metadata = {f"building_{index:04d}": {"electricity": "Yes"} for index in range(2)}
            selected, observed, positive, hours, eligible = select_buildings(
                path, metadata, 1, datetime(2016, 1, 1), datetime(2016, 1, 1) + timedelta(hours=200))
            self.assertEqual(selected, ["building_0000"])


if __name__ == "__main__":
    unittest.main()
