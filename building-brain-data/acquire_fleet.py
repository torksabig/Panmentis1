"""Acquire the pinned public BDG2 electricity source with verified caching."""

import argparse
import json
from pathlib import Path

from extract import REPO, download, save_json
from prepare import sha256


REVISION = "9b97ccbe90096aff42ed4fd6493bf7ae692d7118"
ASSETS = {
    "LICENSE": ("LICENSE", "1df42bd84afc40e676a0cbf3d34e30e5151e3f0d995a68b406178dad3b0e23dc"),
    "metadata.csv": ("data/metadata/metadata.csv", "992d0b29f24f96ad4332bc4dbb534b7bdd7dd2689aad093f94e93068ecddca02"),
    "electricity_cleaned.csv": ("data/meters/cleaned/electricity_cleaned.csv", "b6ffc9b4dfcefe5c753594730a08ae822b0d50fec6815abb8f185591e6c630a3"),
}


def acquire(data):
    manifest_path = data / "fleet_source_manifest.json"
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    cached = {Path(asset["file"]).name: asset for asset in previous.get("assets", [])}
    assets = []
    for name, (relative, expected) in ASSETS.items():
        path = data / "raw/bdg2" / name
        if name in cached and path.exists():
            if sha256(path) != expected or cached[name]["sha256"] != expected:
                raise ValueError(f"Changed cached source: {name}")
            asset = cached[name]
        else:
            url = (f"https://raw.githubusercontent.com/{REPO}/{REVISION}/{relative}" if name == "LICENSE"
                   else f"https://media.githubusercontent.com/media/{REPO}/{REVISION}/{relative}")
            asset = download(url, path, 200 * 1024 * 1024, expected)
            asset["file"] = str(path.relative_to(data))
        assets.append(asset)
        print(f"Verified {name}: {path.stat().st_size:,} bytes")
    save_json(manifest_path, {
        "source": "BDG2", "revision": REVISION, "source_kind": "measured_cleaned",
        "assets": assets, "upstream_pointer_bytes": 174977911,
        "citation": "https://doi.org/10.1038/s41597-020-00712-x",
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    acquire(parser.parse_args().data)
