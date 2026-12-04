"""Acquire the reviewed official LBNL simulated boiler assets."""

import argparse
import json
from pathlib import Path

from extract import download, save_json
from prepare import checked_asset


BASE = "https://fdddata.lbl.gov/data/Simulated_LBNL_FDD_Data_Sets_Boiler_Plant/"
ASSETS = {
    "boiler_scenarios.zip": "LBNL_FDD_Data_Sets_Boiler_Plant.zip",
    "boiler_brick.zip": "LBNL_FDD_Data_Sets_Boiler_Plant_ttl.zip",
    "boiler_guide.pdf": "LBNL_FDD_Data_Sets_Boiler_Plant.pdf",
}


def acquire(data, refresh=False):
    archive_path = data / "lbnl_archive_manifest.json"
    document_path = data / "lbnl_document_manifest.json"
    cached = {}
    if archive_path.exists():
        cached.update({Path(asset["file"]).name: asset for asset in json.loads(archive_path.read_text())["assets"]})
    if document_path.exists():
        record = json.loads(document_path.read_text())
        cached[Path(record["file"]).name] = record
    records = []
    for filename, remote in ASSETS.items():
        relative = "raw/lbnl/" + filename
        previous = cached.get(filename)
        if not refresh and previous and (data / relative).exists():
            checked_asset(data, previous)
            record = previous
        else:
            record = download(BASE + remote, data / relative, 350 * 1024 * 1024)
            record["file"] = relative
        records.append(record)
        print(f"Verified {filename}: {record['bytes']:,} bytes")
    save_json(archive_path, {"source": "lbnl_boiler", "data_kind": "simulation", "licence_status": "review_required", "assets": records[:2]})
    save_json(document_path, records[2])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    acquire(args.data, args.refresh)


if __name__ == "__main__":
    main()
