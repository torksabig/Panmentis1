import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location("extract", Path(__file__).parents[1] / "extract.py")
engine = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(engine)


class ExtractionTests(unittest.TestCase):
    def test_values(self):
        for raw in [None, "", "NaN", "null"]:
            self.assertEqual(engine.numeric_value(raw), ("", "missing"))
        for raw in ["oops", "inf", "-inf"]:
            self.assertEqual(engine.numeric_value(raw), ("", "invalid"))
        self.assertEqual(engine.numeric_value("0"), (0.0, "ok"))

    def test_bdg_bounds_and_timezone(self):
        with tempfile.TemporaryDirectory() as directory:
            meter = Path(directory) / "meter.csv"
            metadata = Path(directory) / "meta.csv"
            meter.write_text("timestamp,building_a,building_b\n2016-01-01 00:00:00,2,3\n2016-01-01 01:00:00,,4\n")
            metadata.write_text("building_id,timezone\nbuilding_a,US/Eastern\n")
            rows = list(engine.bdg_rows(meter, metadata, "gas", 1, 1))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["timezone"], "US/Eastern")
            self.assertEqual(rows[0]["unit"], "unknown")
            self.assertEqual(rows[0]["timestamp"], "2016-01-01 00:00:00")

    def test_duplicate_and_missing_report(self):
        with tempfile.TemporaryDirectory() as directory:
            row = dict.fromkeys(engine.FIELDS, "unknown")
            row.update(value="", quality="missing")
            report = engine.write_rows(Path(directory) / "output.csv", [row, row])
            self.assertEqual(report["rows"], 2)
            self.assertEqual(report["duplicate_keys"], 1)
            self.assertEqual(report["quality_counts"], {"missing": 2})

    def test_xml_entities_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "weather.xml"
            path.write_text('<!DOCTYPE foo [<!ENTITY secret "bad">]><foo/>')
            with self.assertRaises(ValueError):
                list(engine.fmi_rows(path))

    def test_fmi_exception_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "weather.xml"
            path.write_text('<ExceptionReport><ExceptionText>invalid place</ExceptionText></ExceptionReport>')
            with self.assertRaisesRegex(ValueError, "invalid place"):
                list(engine.fmi_rows(path))

    def test_fmi_real_structure(self):
        xml = '''<root xmlns:omso="http://inspire.ec.europa.eu/schemas/omso/3.0"
        xmlns:om="http://www.opengis.net/om/2.0" xmlns:gml="http://www.opengis.net/gml/3.2"
        xmlns:wml2="http://www.opengis.net/waterml/2.0" xmlns:xlink="http://www.w3.org/1999/xlink">
        <omso:PointTimeSeriesObservation>
        <om:observedProperty xlink:href="https://opendata.fmi.fi/meta?param=t2m"/>
        <gml:identifier codeSpace="https://example.org/fmisid">100971</gml:identifier>
        <wml2:MeasurementTVP><wml2:time>2024-01-01T00:00:00Z</wml2:time>
        <wml2:value>NaN</wml2:value></wml2:MeasurementTVP>
        </omso:PointTimeSeriesObservation></root>'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "weather.xml"
            path.write_text(xml)
            rows = list(engine.fmi_rows(path))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["signal"], "t2m")
            self.assertEqual(rows[0]["unit"], "degC")
            self.assertEqual(rows[0]["quality"], "missing")
            self.assertEqual(rows[0]["building_or_station"], "100971")

    def test_download_rejects_pointer_and_wrong_hash(self):
        class Response:
            headers = {}
            url = "https://example.com/file"

            def __init__(self, payload):
                self.payload = payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return None

            def read(self, count):
                chunk, self.payload = self.payload[:count], self.payload[count:]
                return chunk

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "output"
            for payload, checksum in [(b"version https://git-lfs.github.com/spec/v1\n", None), (b"real", "incorrect")]:
                with patch.object(engine.urllib.request, "urlopen", return_value=Response(payload)):
                    with self.assertRaises(ValueError):
                        engine.download("https://example.com/file", path, expected_sha=checksum)
                self.assertFalse(path.exists())

    def test_https_required(self):
        with self.assertRaises(ValueError):
            engine.download("http://example.com/file", "unused")

    def test_download_bound_preserves_previous_file(self):
        class Response:
            headers = {}
            url = "https://example.com/file"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return None

            def read(self, count):
                return b"oversized"[:count]

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "output"
            path.write_text("previous")
            with patch.object(engine.urllib.request, "urlopen", return_value=Response()):
                with self.assertRaises(ValueError):
                    engine.download("https://example.com/file", path, 3)
            self.assertEqual(path.read_text(), "previous")
            self.assertFalse(Path(str(path) + ".part").exists())


if __name__ == "__main__":
    unittest.main()
