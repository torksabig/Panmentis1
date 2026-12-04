"""Bounded public building-data extraction, using Python's standard library."""

import argparse
import csv
import hashlib
import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


REPO = "buds-lab/building-data-genome-project-2"
FIELDS = ["source", "data_kind", "building_or_station", "timestamp", "time_basis",
          "timezone", "signal", "value", "unit", "quality"]
SOURCES = {
    "bdg2": {"url": f"https://github.com/{REPO}", "kind": "measured",
             "benefit": "Meter forecasting, consumption baselines and anomaly screening",
             "limitation": "Not client telemetry; not sufficient for HVAC control validation",
             "license": "Upstream LICENSE: Creative Commons Attribution-ShareAlike 4.0"},
    "fmi": {"url": "https://en.ilmatieteenlaitos.fi/open-data", "kind": "measured_weather",
            "benefit": "Weather context for Finnish heating demand",
            "limitation": "Weather alone cannot establish a building's energy consumption",
            "license": "Review FMI open-data terms and retain attribution"},
    "lbnl_fdd": {"url": "https://faultdetection.lbl.gov/data/", "kind": "mixed",
                 "benefit": "Equipment fault-detection examples and labelled evaluation",
                 "limitation": "Simulation/lab/field origin and labels differ by dataset",
                 "license": "Review each dataset's terms and retain its citation before reuse"},
    "boptest": {"url": "https://ibpsa.github.io/project1-boptest/", "kind": "simulation",
                "benefit": "Repeatable virtual HVAC-control experiments",
                "limitation": "Simulation results do not prove real-building savings",
                "license": "Review simulator and testcase licences"},
}


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def download(url, destination, max_bytes=32 * 1024 * 1024, expected_sha=None):
    if urllib.parse.urlsplit(url).scheme != "https":
        raise ValueError("Only HTTPS sources are supported")
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "AetherBuildingData/0.1"})
            digest = hashlib.sha256()
            size = 0
            with urllib.request.urlopen(request, timeout=45) as response, temporary.open("wb") as output:
                if urllib.parse.urlsplit(response.url).scheme != "https":
                    raise ValueError("Redirect to non-HTTPS source rejected")
                declared = response.headers.get("Content-Length")
                if declared and int(declared) > max_bytes:
                    raise ValueError(f"Download exceeds {max_bytes} byte limit")
                while chunk := response.read(min(65536, max_bytes - size + 1)):
                    size += len(chunk)
                    if size > max_bytes:
                        raise ValueError(f"Download exceeds {max_bytes} byte limit")
                    output.write(chunk)
                    digest.update(chunk)
                if declared and size != int(declared):
                    raise ValueError("Incomplete download")
                resolved_url = response.url
            with temporary.open("rb") as source:
                prefix = source.read(256)
            if prefix.startswith(b"version https://git-lfs.github.com/spec/"):
                raise ValueError("Received a Git LFS pointer, not dataset bytes")
            checksum = digest.hexdigest()
            if expected_sha and checksum != expected_sha:
                raise ValueError("Dataset SHA256 does not match upstream LFS object")
            temporary.replace(destination)
            return {"url": url, "resolved_url": resolved_url, "file": str(destination),
                    "bytes": size, "sha256": checksum, "complete_asset": True,
                    "retrieved_at": datetime.now(timezone.utc).isoformat()}
        except (OSError, ValueError) as error:
            temporary.unlink(missing_ok=True)
            retryable = isinstance(error, (TimeoutError, urllib.error.URLError))
            if isinstance(error, urllib.error.HTTPError):
                retryable = error.code in {429, 500, 502, 503, 504}
            if not retryable or attempt == 2:
                raise
            time.sleep(2 ** attempt)


def read_json_url(url, path):
    record = download(url, path, 2 * 1024 * 1024)
    return json.loads(Path(path).read_text(encoding="utf-8")), record


def numeric_value(raw):
    if raw is None or not str(raw).strip() or str(raw).lower() in {"nan", "null", "na"}:
        return "", "missing"
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return "", "invalid"
    if not math.isfinite(value):
        return "", "invalid"
    return value, "ok"


def write_rows(path, rows):
    counts = Counter()
    seen = set()
    duplicates = 0
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(str(path) + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=FIELDS)
            writer.writeheader()
            for row in rows:
                key = tuple(row[field] for field in ["source", "building_or_station", "timestamp", "signal"])
                duplicates += key in seen
                seen.add(key)
                counts[row["quality"]] += 1
                writer.writerow(row)
        temporary.replace(path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return {"rows": sum(counts.values()), "quality_counts": dict(counts),
            "duplicate_keys": duplicates, "missing_values_imputed": False,
            "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def bdg_rows(meter_path, metadata_path, meter, hours, buildings, unit="unknown"):
    with Path(metadata_path).open(encoding="utf-8", newline="") as metadata_file:
        metadata = {row["building_id"]: row for row in csv.DictReader(metadata_file)}
    with Path(meter_path).open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or reader.fieldnames[0] != "timestamp":
            raise ValueError("Expected BDG2 timestamp column")
        selected = reader.fieldnames[1:buildings + 1]
        if not selected:
            raise ValueError("No meter columns found")
        for index, row in enumerate(reader):
            if index >= hours:
                break
            datetime.fromisoformat(row["timestamp"])
            for building in selected:
                value, quality = numeric_value(row[building])
                yield {"source": "bdg2", "data_kind": "measured", "building_or_station": building,
                       "timestamp": row["timestamp"], "time_basis": "source_local_unconverted",
                       "timezone": metadata.get(building, {}).get("timezone", "unknown"),
                       "signal": meter, "value": value, "unit": unit, "quality": quality}


def fmi_rows(path):
    content = Path(path).read_bytes()
    if b"<!DOCTYPE" in content.upper() or b"<!ENTITY" in content.upper():
        raise ValueError("XML DTD/entities are not accepted")
    root = ET.fromstring(content)
    if root.tag.endswith("ExceptionReport"):
        raise ValueError("FMI returned an exception: " + " ".join(root.itertext()).strip())
    namespace = {"om": "http://www.opengis.net/om/2.0",
                 "wml2": "http://www.opengis.net/waterml/2.0",
                 "gml": "http://www.opengis.net/gml/3.2"}
    for observation in root.findall(".//{http://inspire.ec.europa.eu/schemas/omso/3.0}PointTimeSeriesObservation"):
        prop = observation.find("om:observedProperty", namespace)
        href = prop.get("{http://www.w3.org/1999/xlink}href", "") if prop is not None else ""
        signal = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query).get("param", ["unknown"])[0]
        identifiers = observation.findall(".//gml:identifier", namespace)
        station = next((item.text for item in identifiers if item.get("codeSpace", "").endswith("fmisid")), "unknown")
        for point in observation.findall(".//wml2:MeasurementTVP", namespace):
            timestamp = point.findtext("wml2:time", namespaces=namespace)
            if not timestamp or datetime.fromisoformat(timestamp.replace("Z", "+00:00")).utcoffset() is None:
                raise ValueError("FMI observation lacks an offset-aware timestamp")
            value, quality = numeric_value(point.findtext("wml2:value", namespaces=namespace))
            yield {"source": "fmi", "data_kind": "measured_weather", "building_or_station": station,
                   "timestamp": timestamp, "time_basis": "offset_aware", "timezone": "UTC",
                   "signal": signal, "value": value,
                   "unit": {"t2m": "degC", "rh": "%", "ws_10min": "m/s"}.get(signal, "unknown"),
                   "quality": quality}


def extract_bdg(args):
    output = args.output
    commit, commit_record = read_json_url(f"https://api.github.com/repos/{REPO}/commits/master", output / "raw/bdg2/commit.json")
    revision = commit["sha"]
    assets = [commit_record]
    for relative in ["LICENSE", "data/metadata/metadata.csv", f"data/meters/cleaned/{args.meter}_cleaned.csv"]:
        target = output / "raw/bdg2" / Path(relative).name
        raw_url = f"https://raw.githubusercontent.com/{REPO}/{revision}/{relative}"
        if relative == "LICENSE":
            assets.append(download(raw_url, target, args.max_bytes))
            continue
        pointer = urllib.request.urlopen(urllib.request.Request(raw_url, headers={"User-Agent": "AetherBuildingData/0.1"}), timeout=45).read(1024).decode()
        match = re.fullmatch(r"version https://git-lfs.github.com/spec/v1\noid sha256:([a-f0-9]{64})\nsize ([0-9]+)\n?", pointer)
        if not match:
            raise ValueError("Unexpected BDG2 LFS pointer format")
        if int(match[2]) > args.max_bytes:
            raise ValueError("Dataset exceeds download bound; increase --max-bytes explicitly")
        assets.append(download(f"https://media.githubusercontent.com/media/{REPO}/{revision}/{relative}", target, args.max_bytes, match[1]))
    normalized = output / f"normalized/bdg2_{args.meter}.csv"
    quality = write_rows(normalized, bdg_rows(output / f"raw/bdg2/{args.meter}_cleaned.csv", output / "raw/bdg2/metadata.csv", args.meter, args.hours, args.buildings, args.unit))
    return {"source": "bdg2", "revision": revision, "assets": assets, "normalized": str(normalized),
            "selection": {"first_hours": args.hours, "first_buildings": args.buildings, "partial_dataset": True},
            "quality": quality, "warnings": ["Source local timestamps retained; DST ambiguity not resolved", "No client-specific calibration", "Meter unit unknown unless explicitly supplied"]}


def extract_weather(args):
    start = datetime.fromisoformat(args.start.replace("Z", "+00:00"))
    end = datetime.fromisoformat(args.end.replace("Z", "+00:00"))
    if start.utcoffset() is None or end.utcoffset() is None or end < start:
        raise ValueError("Provide ordered offset-aware start/end timestamps")
    if (end - start).total_seconds() > 7 * 86400:
        raise ValueError("Weather requests are capped at seven days; run separate windows")
    query = {"service": "WFS", "version": "2.0.0", "request": "getFeature",
             "storedquery_id": "fmi::observations::weather::timevaluepair", "place": args.place,
             "starttime": start.astimezone(timezone.utc).isoformat(), "endtime": end.astimezone(timezone.utc).isoformat(),
             "timestep": 60, "parameters": "t2m,rh,ws_10min"}
    asset = download("https://opendata.fmi.fi/wfs?" + urllib.parse.urlencode(query), args.output / "raw/fmi/weather.xml", args.max_bytes)
    normalized = args.output / "normalized/fmi_weather.csv"
    quality = write_rows(normalized, fmi_rows(args.output / "raw/fmi/weather.xml"))
    if not quality["rows"]:
        raise ValueError("FMI returned no observations")
    return {"source": "fmi", "assets": [asset], "normalized": str(normalized), "quality": quality,
            "request": query, "warnings": ["Weather is not building telemetry; do not join unrelated buildings by date alone"]}


def discover(args):
    result = {"sources": SOURCES, "fdd_dataset_pages": [], "fdd_submissions": [],
              "fdd_assets": [], "boptest_testcases": None, "errors": {}}
    for source, url, filename in [("lbnl_fdd", SOURCES["lbnl_fdd"]["url"], "fdd_catalog.html"),
                                   ("boptest", "https://api.boptest.net/testcases", "boptest_testcases.json")]:
        try:
            asset = download(url, args.output / "raw/catalog" / filename, 2 * 1024 * 1024)
            content = Path(asset["file"]).read_text(encoding="utf-8")
            if source == "lbnl_fdd":
                pages = sorted(set(re.findall(r'https://faultdetection\.lbl\.gov/dataset/[^"<>\s]+', content)))
                result["fdd_dataset_pages"] = pages
                submissions = set(re.findall(r"https://data\.openei\.org/submissions/\d+", content))
                for index, page in enumerate(pages[:10]):
                    try:
                        page_asset = download(page, args.output / "raw/catalog" / f"fdd_dataset_{index}.html", 2 * 1024 * 1024)
                        result.setdefault("assets", []).append(page_asset)
                        page_content = Path(page_asset["file"]).read_text(encoding="utf-8")
                        submissions.update(re.findall(r"https://data\.openei\.org/submissions/\d+", page_content))
                        for asset_url in sorted(set(re.findall(r'href="(https://[^"<>\s]+\.(?:zip|pdf))"', page_content))):
                            result["fdd_assets"].append({"dataset_page": page, "url": asset_url,
                                                         "provenance": "review_dataset_page",
                                                         "downloaded": False})
                    except (OSError, ValueError) as error:
                        result["errors"][page] = str(error)
                result["fdd_submissions"] = sorted(submissions)
                if not result["fdd_submissions"] and not result["fdd_assets"]:
                    result["errors"][source] = "No dataset assets found; use official catalogue manually"
            else:
                payload = json.loads(content)
                if isinstance(payload, dict) and payload.get("status", 200) != 200:
                    raise ValueError("BOPTEST reports an unsuccessful status")
                result["boptest_testcases"] = payload
            result.setdefault("assets", []).append(asset)
        except (OSError, ValueError) as error:
            result["errors"][source] = str(error)
    result["warnings"] = ["Discovery is not dataset extraction", "No simulator was created, advanced or controlled", "FDD labels and licences require per-submission review"]
    return result


def positive_integer(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("Must be positive")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ["bdg", "weather", "discover"]:
        command = commands.add_parser(name)
        command.add_argument("--output", type=Path, default=Path("data"))
        command.add_argument("--max-bytes", type=positive_integer, default=32 * 1024 * 1024)
        if name == "bdg":
            command.add_argument("--meter", choices=["gas", "electricity", "hotwater", "chilledwater", "steam", "solar", "water", "irrigation"], default="gas")
            command.add_argument("--hours", type=positive_integer, default=168)
            command.add_argument("--buildings", type=positive_integer, default=3)
            command.add_argument("--unit", default="unknown", help="Explicit upstream-verified unit; no conversion is applied")
        if name == "weather":
            command.add_argument("--place", default="Helsinki")
            command.add_argument("--start", required=True)
            command.add_argument("--end", required=True)
    args = parser.parse_args()
    result = {"bdg": extract_bdg, "weather": extract_weather, "discover": discover}[args.command](args)
    result["engine_version"] = "0.1.0"
    result["source_notes"] = SOURCES
    for asset in result.get("assets", []):
        asset["file"] = str(Path(asset["file"]).relative_to(args.output))
    if result.get("normalized"):
        result["normalized"] = str(Path(result["normalized"]).relative_to(args.output))
    save_json(args.output / f"{args.command}_manifest.json", result)
    print(json.dumps({"manifest": str(args.output / f"{args.command}_manifest.json"), "quality": result.get("quality"), "errors": result.get("errors", {})}, indent=2))


if __name__ == "__main__":
    main()
