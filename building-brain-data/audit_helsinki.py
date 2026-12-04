"""Verify a Helsinki extraction against its retained source payloads."""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from acquire_helsinki import LOCAL, energy_index, energy_quality, monthly_weather, property_roster
from extract import fmi_rows, save_json


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def audit(root):
    manifest = json.loads((root / "helsinki_manifest.json").read_text())
    for asset in manifest["assets"]:
        path = root / asset["file"]
        payload = path.read_bytes()
        require(len(payload) == asset["bytes"], f"Source size mismatch: {path.name}")
        require(hashlib.sha256(payload).hexdigest() == asset["sha256"], f"Source hash mismatch: {path.name}")
    source_properties = json.loads((root / "raw/properties.json").read_text())
    names = {record["locationName"] for record in property_roster(source_properties)}
    start_year, end_year = (int(month[:4]) for month in manifest["period"])
    months = [f"{year}-{month:02}" for year in range(start_year, end_year + 1) for month in range(1, 13)]
    sources = [json.loads(path.read_text()) for path in sorted((root / "raw").glob("energy_*.json"))
               if ".receipt." not in path.name]
    records, duplicates, conflicts, ignored = energy_index(sources, names, start_year, end_year)
    energy = read_csv(root / "helsinki_monthly_energy.csv")
    expected = {(name, month, group) for name in names for month in months for group in ["Heat", "Electricity"]}
    observed = set()
    for row in energy:
        key = row["property_id"], row["month"], row["signal"]
        require(key not in observed, f"Duplicate energy key: {key}")
        observed.add(key)
        source = records.get(key)
        quality = energy_quality(source, key in conflicts)
        require(row["quality"] == quality, f"Incorrect source quality: {key}")
        if quality in {"ok", "zero_review"}:
            require(float(row["value"]) == source["value"], f"Changed measurement: {key}")
        else:
            require(row["value"] == "", f"Imputed or unrejected measurement: {key}")
        require(row["source_timestamp"] == (source["timestamp"] if source else ""), f"Changed timestamp: {key}")
    require(observed == expected, "Energy grid does not match catalog locations/months/signals")
    require(dict(Counter(row["quality"] for row in energy)) == manifest["energy_quality"], "Energy quality counts differ")
    require(len(records) == manifest["source_unique_monthly_records"], "Source record count differs")
    require(duplicates == manifest["overlap_duplicates_removed"], "Duplicate count differs")
    require(len(conflicts) == manifest["conflicting_month_keys"], "Conflict count differs")
    require(dict(ignored) == manifest["out_of_roster_records_excluded"], "Excluded names differ")
    metadata = read_csv(root / "helsinki_property_metadata.csv")
    require(len(metadata) == len(names) and {row["property_id"] for row in metadata} == names, "Metadata roster differs")
    links = read_csv(root / "helsinki_building_links.csv")
    link_keys = {(row["property_id"], row["building_code"], row["building_name"]) for row in links}
    require(len(links) == len(link_keys), "Duplicate building links")
    require(all(row["property_id"] in names for row in links), "Building link outside roster")
    require(len({row["building_code"] for row in links if row["building_code"]}) == manifest["linked_building_codes_unique"], "Building code count differs")
    coverage = read_csv(root / "helsinki_quality.csv")
    require(len(coverage) == len(names) * 2, "Coverage row count differs")
    quality_by_series = {}
    for row in energy:
        key = row["property_id"], row["signal"]
        quality_by_series.setdefault(key, Counter())[row["quality"]] += 1
    coverage_keys = set()
    for row in coverage:
        key = row["property_id"], row["signal"]
        require(key not in coverage_keys and key in quality_by_series, "Duplicate or unknown coverage series")
        coverage_keys.add(key)
        counts = quality_by_series[key]
        require(int(row["positive_months"]) == counts["ok"], "Positive coverage count differs")
        require(int(row["zero_months"]) == counts["zero_review"], "Zero coverage count differs")
        require(int(row["missing_months"]) == counts["missing"], "Missing coverage count differs")
        require(float(row["usable_coverage"]) == (counts["ok"] + counts["zero_review"]) / len(months), "Usable coverage differs")
    weather = read_csv(root / "fmi_hourly_temperature.csv")
    source_weather = [row for path in sorted((root / "raw").glob("fmi_*.xml")) for row in fmi_rows(path)]
    require(len(weather) == len(source_weather), "Raw weather row count differs")
    for row, source in zip(weather, source_weather):
        require(all(row[field] == str(value) for field, value in source.items()), "Changed raw weather observation")
    require(dict(Counter(row["quality"] for row in weather)) == manifest["weather_quality"], "Weather quality count differs")
    timestamps = set()
    start = datetime(start_year, 1, 1, tzinfo=LOCAL).astimezone(timezone.utc)
    stop = datetime(end_year + 1, 1, 1, tzinfo=LOCAL).astimezone(timezone.utc)
    for row in weather:
        timestamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
        require(start <= timestamp < stop, "Weather outside requested interval")
        require(timestamp not in timestamps, "Duplicate weather hour")
        require(timestamp.minute == 0 and timestamp.second == 0, "Non-hourly weather timestamp")
        timestamps.add(timestamp)
        if row["quality"] == "ok":
            row["value"] = float(row["value"])
            require(math.isfinite(row["value"]), "Nonfinite usable weather value")
    monthly = monthly_weather(weather, months)
    saved_monthly = read_csv(root / "fmi_monthly_temperature.csv")
    require(len(saved_monthly) == len(monthly), "Weather month count differs")
    for computed, saved in zip(monthly, saved_monthly):
        require(all(str(value) == saved[field] for field, value in computed.items()), "Weather aggregation differs")
    monthly_by_month = {row["month"]: row for row in saved_monthly}
    joined = read_csv(root / "helsinki_energy_weather.csv")
    require(len(joined) == len(energy), "Joined row count differs")
    for original, row in zip(energy, joined):
        require(all(row[field] == value for field, value in original.items()), "Join changed energy record")
        weather_month = monthly_by_month[row["month"]]
        require(row["mean_temperature_degC"] == weather_month["mean_temperature_degC"], "Join temperature differs")
        require(row["weather_coverage"] == weather_month["coverage"], "Join weather coverage differs")
    checksums = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(root.glob("*.csv"))}
    result = {"status": "passed", "source_assets_verified": len(manifest["assets"]),
              "property_locations": len(names), "energy_grid_rows": len(energy),
              "source_monthly_records": len(records), "weather_rows": len(weather),
              "expected_weather_hours": int((stop - start).total_seconds() / 3600),
              "energy_quality": manifest["energy_quality"], "normalized_csv_sha256": checksums,
              "missing_values_imputed": False}
    save_json(root / "helsinki_audit.json", result)
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    audit(parser.parse_args().root)
