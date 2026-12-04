import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1]))
import acquire_boiler
import prepare


class AcquisitionTests(unittest.TestCase):
    def test_cache_is_verified_and_changed_bytes_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            records = []
            for filename in acquire_boiler.ASSETS:
                path = data / "raw/lbnl" / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
                records.append({"file": str(path.relative_to(data)), "bytes": 7,
                                "sha256": prepare.sha256(path)})
            (data / "lbnl_archive_manifest.json").write_text(json.dumps({"assets": records[:2]}))
            (data / "lbnl_document_manifest.json").write_text(json.dumps(records[2]))
            with patch.object(acquire_boiler, "download") as download:
                acquire_boiler.acquire(data)
                download.assert_not_called()
                (data / records[0]["file"]).write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    acquire_boiler.acquire(data)
                download.assert_not_called()


if __name__ == "__main__":
    unittest.main()
