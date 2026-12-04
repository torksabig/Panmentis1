import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import prepare


class PreparationTests(unittest.TestCase):
    def test_split_boundaries(self):
        self.assertEqual(prepare.split_for("2018-09-29 23:00:00"), "train")
        self.assertEqual(prepare.split_for("2018-09-30 00:00:00"), "purge")
        self.assertEqual(prepare.split_for("2018-10-01 00:00:00"), "validation")
        self.assertEqual(prepare.split_for("2018-11-30 23:00:00"), "purge")
        self.assertEqual(prepare.split_for("2018-12-01 00:00:00"), "test")
        with self.assertRaises(ValueError):
            prepare.split_for("2018-01-01T00:00:00Z")

    def test_fault_mapping(self):
        self.assertEqual(prepare.scenario_label("BoilerPlant.csv")["is_fault"], 0)
        self.assertEqual(prepare.scenario_label("BoilerPlant_boiler_bias_-2.csv")["fault_intensity"], "-2 degC_bias")
        self.assertEqual(prepare.scenario_label("BoilerPlant_boiler_foul_065.csv")["fault_intensity"], "65 percent_heat_transfer_coefficient_remaining")
        for name in ["invented.csv", "BoilerPlant_boiler_bias_99.csv"]:
            with self.assertRaises(ValueError):
                prepare.scenario_label(name)

    def test_dst(self):
        self.assertEqual(prepare.time_quality("2016-11-06 01:00:00", "US/Eastern"), "dst_ambiguous")
        self.assertEqual(prepare.time_quality("2016-03-13 02:00:00", "US/Eastern"), "dst_nonexistent")
        self.assertEqual(prepare.time_quality("2016-01-01 02:00:00", "unknown"), "unknown_timezone")

    def test_archive_bounds_and_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.zip"
            for name in ["../secret.csv", "/secret.csv", "..\\secret.csv"]:
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr(name, "text")
                with zipfile.ZipFile(path) as archive, self.assertRaises(ValueError):
                    prepare.safe_members(archive)
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("safe.csv", "12345")
            with zipfile.ZipFile(path) as archive, self.assertRaises(ValueError):
                prepare.safe_members(archive, maximum_expanded=4)

    def test_empty_output_preserves_previous(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "records.csv"
            path.write_text("previous")
            with self.assertRaises(ValueError):
                prepare.atomic_csv(path, ["value"], iter([]))
            self.assertEqual(path.read_text(), "previous")

    def test_feature_and_unit_gates(self):
        self.assertEqual(prepare.signal_unit("OA_TEMP"), "degF")
        self.assertEqual(prepare.signal_unit("HWL_DPSPT"), "unknown_documentation_conflict")
        self.assertEqual(len(set(prepare.BOILER_SIGNALS) - set(prepare.EXCLUDED_FEATURES)), 19)


if __name__ == "__main__":
    unittest.main()
