import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from acquire_helsinki import energy_index, energy_quality, monthly_weather, property_roster


class HelsinkiTests(unittest.TestCase):
    def test_catalog_duplicates_and_aliases(self):
        rows = property_roster([{"locationName": "one", "propertyName": None, "propertyCode": None},
                                {"locationName": "one", "propertyName": "named", "propertyCode": "code"}])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["propertyCode"], "code")

    def test_overlapping_searches_and_conflicts(self):
        record = {"locationName": "property", "timestamp": "2025-01-31T00:00:00",
                  "reportingGroup": "Heat", "value": 5, "unit": "kWh"}
        records, duplicates, conflicts, ignored = energy_index([[record], [record]], {"property"}, 2025, 2025)
        self.assertEqual(len(records), 1)
        self.assertEqual(duplicates, 1)
        self.assertFalse(conflicts)
        records, duplicates, conflicts, ignored = energy_index([[record], [{**record, "value": 6}]], {"property"}, 2025, 2025)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(energy_quality(record, True), "conflicting_source_records")

    def test_quality_preserves_zero_and_missing(self):
        self.assertEqual(energy_quality(None), "missing")
        self.assertEqual(energy_quality({"value": 0, "unit": "kWh"}), "zero_review")
        self.assertEqual(energy_quality({"value": -1, "unit": "kWh"}), "invalid")
        self.assertEqual(energy_quality({"value": float("nan"), "unit": "kWh"}), "invalid")
        self.assertEqual(energy_quality({"value": 1, "unit": "MWh"}), "unexpected_unit")

    def test_local_month_and_dst_expected_hours(self):
        rows = [{"timestamp": "2025-02-28T22:00:00Z", "building_or_station": "100971",
                 "signal": "t2m", "value": 3, "quality": "ok"}]
        result = monthly_weather(rows, ["2025-02", "2025-03", "2025-10"])
        self.assertEqual(result[0]["valid_hours"], 0)
        self.assertEqual(result[1]["mean_temperature_degC"], 3)
        self.assertEqual(result[1]["expected_hours"], 743)
        self.assertEqual(result[2]["expected_hours"], 745)
        self.assertEqual(result[1]["quality"], "partial")

    def test_outside_roster_not_counted(self):
        records, duplicates, conflicts, ignored = energy_index([[{"locationName": "other"}]], {"property"}, 2025, 2025)
        self.assertFalse(records)
        self.assertEqual(ignored["other"], 1)

    def test_fall_dst_repeated_hour_not_collapsed(self):
        rows = [{"timestamp": timestamp, "building_or_station": "100971",
                 "signal": "t2m", "value": value, "quality": "ok"}
                for timestamp, value in [("2025-10-26T00:00:00Z", 3), ("2025-10-26T01:00:00Z", 5)]]
        result = monthly_weather(rows, ["2025-10"])
        self.assertEqual(result[0]["valid_hours"], 2)
        self.assertEqual(result[0]["mean_temperature_degC"], 4)


if __name__ == "__main__":
    unittest.main()
