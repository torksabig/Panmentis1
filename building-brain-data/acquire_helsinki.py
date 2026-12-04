"""Extract public Helsinki property meters and FMI temperature with provenance."""

import argparse
import csv
import hashlib
import json
import math
import time
import urllib.error
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from extract import download, fmi_rows, save_json


BASE = "https://helsinki-openapi.nuuka.cloud"
CATALOG = "https://hri.fi/data/api/3/action/package_show?id=helsingin-kaupungin-palvelukiinteistojen-energiankulutustietoja"
LOCAL = ZoneInfo("Europe/Helsinki")


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def fetch_asset(url, path):
    receipt_path = path.with_suffix(path.suffix + ".receipt.json")
    if path.exists() and receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
        if receipt["url"] == url and receipt["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest():
            return receipt
    time.sleep(0.15)
    receipt = download(url, path, 32 * 1024 * 1024)
    save_json(receipt_path, receipt)
    return receipt


def api_url(endpoint, **parameters):
    return BASE + "/api/v1.0/" + endpoint + "?" + urllib.parse.urlencode(parameters)


def property_roster(properties):
    grouped = defaultdict(list)
    for record in properties:
        grouped[record["locationName"]].append(record)
    rows = []
    for name, candidates in sorted(grouped.items()):
        merged = {"locationName": name}
        for field in ["propertyName", "propertyCode"]:
            merged[field] = " | ".join(sorted({record[field] for record in candidates if record.get(field)}))
        rows.append(merged)
    return rows


def energy_index(payloads, names, start_year, end_year):
    records = {}
    duplicates = 0
    conflicts = set()
    ignored = Counter()
    for payload in payloads:
        for record in payload:
            if record.get("locationName") not in names:
                ignored[record.get("locationName", "unknown")] += 1
                continue
            timestamp = datetime.fromisoformat(record["timestamp"])
            if not start_year <= timestamp.year <= end_year:
                raise ValueError("Energy response outside requested year range")
            key = (record["locationName"], timestamp.strftime("%Y-%m"), record["reportingGroup"])
            if key in records:
                duplicates += 1
                if records[key] != record:
                    conflicts.add(key)
            else:
                records[key] = record
    return records, duplicates, conflicts, ignored


def energy_quality(record, conflict=False):
    if conflict:
        return "conflicting_source_records"
    if record is None or record.get("value") is None:
        return "missing"
    value = record["value"]
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return "invalid"
    if record.get("unit") != "kWh":
        return "unexpected_unit"
    return "zero_review" if value == 0 else "ok"


def monthly_weather(records, months):
    grouped = defaultdict(dict)
    for record in records:
        timestamp = datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00")).astimezone(timezone.utc)
        month = timestamp.astimezone(LOCAL).strftime("%Y-%m")
        if month not in months:
            continue
        if record["building_or_station"] != "100971" or record["signal"] != "t2m":
            raise ValueError("Unexpected FMI station or signal")
        if timestamp in grouped[month] and grouped[month][timestamp] != record:
            raise ValueError("Conflicting FMI timestamp")
        grouped[month][timestamp] = record
    output = []
    for month in months:
        start = datetime.fromisoformat(month + "-01").replace(tzinfo=LOCAL)
        end = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        expected = int((end.astimezone(timezone.utc) - start.astimezone(timezone.utc)).total_seconds() / 3600)
        valid = [record["value"] for record in grouped[month].values() if record["quality"] == "ok"]
        output.append({"month": month, "station_id": "100971", "station_name": "Helsinki Kaisaniemi",
                       "expected_hours": expected, "returned_hours": len(grouped[month]),
                       "valid_hours": len(valid), "coverage": len(valid) / expected,
                       "mean_temperature_degC": sum(valid) / len(valid) if valid else "",
                       "quality": "complete" if len(valid) == expected else "partial",
                       "spatial_basis": "city_weather_proxy_not_property_sensor"})
    return output


def run(output, start_year, end_year):
    raw = output / "raw"
    assets = []
    errors = []

    def fetch_json(url, filename):
        path = raw / filename
        assets.append(fetch_asset(url, path))
        payload = json.loads(path.read_text())
        if isinstance(payload, dict) and payload.get("errorCode"):
            raise ValueError(str(payload))
        return payload

    catalog = fetch_json(CATALOG, "hri_catalog.json")["result"]
    fetch_json(BASE + "/swagger/Nuuka%20Open%20API/swagger.json", "nuuka_swagger.json")
    source_properties = fetch_json(api_url("Property/List", Customer="Helsinki"), "properties.json")
    properties = property_roster(source_properties)
    names = {record["locationName"] for record in properties}
    prefixes = sorted({name[:2] for name in names})
    details = {}
    metadata_conflicts = set()
    payloads = []
    for index, prefix in enumerate(prefixes):
        try:
            found = fetch_json(api_url("Property/Search", SearchFromRecord="LocationName", SearchString=prefix),
                               f"properties_{index:02}.json")
            if len(found) >= 100000:
                raise ValueError("Property result hits row cap")
            for record in found:
                if record["locationName"] in names:
                    if record["locationName"] in details and details[record["locationName"]] != record:
                        metadata_conflicts.add(record["locationName"])
                        previous = details[record["locationName"]]
                        for field in ["purposeOfUse", "buildingType", "heatedArea", "totalArea"]:
                            if previous.get(field) != record.get(field):
                                record[field] = ""
                        buildings = {json.dumps(building, sort_keys=True): building for building in previous.get("buildings", []) + record.get("buildings", [])}
                        record["buildings"] = list(buildings.values())
                    details[record["locationName"]] = record
        except (OSError, ValueError) as error:
            errors.append({"type": "property_metadata", "prefix": prefix, "error": str(error)})
        for group in ["Heat", "Electricity"]:
            try:
                data = fetch_json(api_url("EnergyData/Monthly/ListByProperty", Record="LocationName", SearchString=prefix,
                                          ReportingGroup=group, StartTime=f"{start_year}-01-01",
                                          EndTime=f"{end_year}-12-31", Normalization="false"),
                                  f"energy_{index:02}_{group}.json")
                if not isinstance(data, list) or len(data) >= 100000:
                    raise ValueError("Energy response invalid or hits API row cap")
                if any(record.get("reportingGroup") != group for record in data):
                    raise ValueError("Unexpected energy reporting group")
                payloads.append(data)
            except (OSError, ValueError) as error:
                errors.append({"type": group, "prefix": prefix, "error": str(error)})
        print(f"Helsinki {index + 1}/{len(prefixes)}: {prefix}", flush=True)
    records, duplicates, conflicts, ignored = energy_index(payloads, names, start_year, end_year)
    months = [f"{year}-{month:02}" for year in range(start_year, end_year + 1) for month in range(1, 13)]
    energy = []
    coverage = []
    building_links = []
    metadata = []
    for property_record in sorted(properties, key=lambda record: record["locationName"]):
        name = property_record["locationName"]
        detail = details.get(name, {})
        metadata.append({"property_id": name, "property_name": property_record["propertyName"],
                         "property_code": property_record["propertyCode"],
                         "purpose_of_use": detail.get("purposeOfUse", ""),
                         "building_type": detail.get("buildingType", ""),
                         "heated_area_m2": detail.get("heatedArea", ""),
                         "total_area_m2": detail.get("totalArea", ""),
                         "linked_building_count": len({building.get("buildingCode") for building in detail.get("buildings", []) if building.get("buildingCode")}),
                         "metadata_quality": "conflicting_variants_review" if name in metadata_conflicts else "available" if detail else "missing",
                         "coordinates": "retained_in_raw_only_due_to_catalog_CRS_conflict"})
        linked_buildings = {(building.get("buildingCode", ""), building.get("locationName", "")) for building in detail.get("buildings", [])}
        for building_code, building_name in sorted(linked_buildings):
            building_links.append({"property_id": name, "building_code": building_code,
                                   "building_name": building_name,
                                   "meter_scope": "property_main_meter_not_individual_building"})
        for group in ["Heat", "Electricity"]:
            counts = Counter()
            for month in months:
                key = name, month, group
                record = records.get(key)
                quality = energy_quality(record, key in conflicts)
                counts[quality] += 1
                energy.append({"property_id": name, "month": month, "signal": group,
                               "value": record["value"] if quality in {"ok", "zero_review"} else "",
                               "unit": record.get("unit", "") if record else "kWh",
                               "source_timestamp": record["timestamp"] if record else "",
                               "quality": quality, "meter_scope": "property_main_meter",
                               "time_basis": "source_month_label_timezone_unspecified",
                               "normalization": "false"})
            coverage.append({"property_id": name, "signal": group, "expected_months": len(months),
                             "positive_months": counts["ok"], "zero_months": counts["zero_review"],
                             "missing_months": counts["missing"],
                             "rejected_months": sum(counts.values()) - counts["ok"] - counts["zero_review"] - counts["missing"],
                             "usable_coverage": (counts["ok"] + counts["zero_review"]) / len(months)})
    weather = []
    current = datetime(start_year, 1, 1, tzinfo=LOCAL).astimezone(timezone.utc)
    stop = datetime(end_year + 1, 1, 1, tzinfo=LOCAL).astimezone(timezone.utc)
    weather_index = 0
    while current < stop:
        end = min(current + timedelta(days=7), stop)
        query = {"service": "WFS", "version": "2.0.0", "request": "getFeature",
                 "storedquery_id": "fmi::observations::weather::timevaluepair", "fmisid": "100971",
                 "starttime": current.isoformat(), "endtime": (end - timedelta(hours=1)).isoformat(),
                 "timestep": 60, "parameters": "t2m"}
        path = raw / f"fmi_{weather_index:03}.xml"
        try:
            assets.append(fetch_asset("https://opendata.fmi.fi/wfs?" + urllib.parse.urlencode(query), path))
            weather.extend(fmi_rows(path))
        except (OSError, ValueError) as error:
            errors.append({"type": "weather", "start": current.isoformat(), "error": str(error)})
        current = end
        weather_index += 1
        if weather_index % 10 == 0:
            print(f"FMI windows: {weather_index}", flush=True)
    weather_months = monthly_weather(weather, months)
    weather_by_month = {record["month"]: record for record in weather_months}
    joined = [{**record, "mean_temperature_degC": weather_by_month[record["month"]]["mean_temperature_degC"],
               "weather_coverage": weather_by_month[record["month"]]["coverage"],
               "weather_station": "100971", "weather_basis": "city_proxy"} for record in energy]
    for filename, rows in [("helsinki_property_metadata.csv", metadata), ("helsinki_building_links.csv", building_links),
                           ("helsinki_monthly_energy.csv", energy), ("helsinki_quality.csv", coverage),
                           ("fmi_hourly_temperature.csv", weather), ("fmi_monthly_temperature.csv", weather_months),
                           ("helsinki_energy_weather.csv", joined)]:
        if rows:
            write_csv(output / filename, list(rows[0]), rows)
    manifest = {"version": "helsinki-v0.1", "created_at": datetime.now(timezone.utc).isoformat(),
                "period": [months[0], months[-1]], "catalog": CATALOG,
                "attribution": "City of Helsinki / Nuuka open API; Finnish Meteorological Institute",
                "helsinki_license": {"title": catalog["license_title"], "url": catalog["license_url"]},
                "weather_license": {"title": "CC BY 4.0", "url": "https://en.ilmatieteenlaitos.fi/open-data-licence"},
                "properties_listed": len(names), "property_metadata_available": len(details),
                "raw_property_list_rows": len(source_properties),
                "duplicate_location_rows_collapsed": len(source_properties) - len(names),
                "metadata_conflict_locations": sorted(metadata_conflicts),
                "linked_building_codes_unique": len({row["building_code"] for row in building_links if row["building_code"]}),
                "properties_with_positive_heat": len({row["property_id"] for row in coverage if row["signal"] == "Heat" and row["positive_months"]}),
                "properties_with_positive_electricity": len({row["property_id"] for row in coverage if row["signal"] == "Electricity" and row["positive_months"]}),
                "properties_with_full_positive_heat": sum(row["signal"] == "Heat" and row["positive_months"] == len(months) for row in coverage),
                "properties_with_full_positive_electricity": sum(row["signal"] == "Electricity" and row["positive_months"] == len(months) for row in coverage),
                "energy_grid_rows": len(energy), "energy_quality": dict(Counter(row["quality"] for row in energy)),
                "source_unique_monthly_records": len(records), "overlap_duplicates_removed": duplicates,
                "conflicting_month_keys": len(conflicts), "out_of_roster_records_excluded": dict(ignored),
                "weather_rows": len(weather), "weather_quality": dict(Counter(row["quality"] for row in weather)),
                "weather_complete_months": sum(row["quality"] == "complete" for row in weather_months),
                "missing_values_imputed": False, "errors": errors,
                "assets": [{**asset, "file": str(Path(asset["file"]).relative_to(output))} for asset in assets],
                "limitations": ["Counts refer to API location names, not confirmed unique physical properties. Multiple names can share property codes; entity resolution is required.",
                                "Properties are not individual buildings; never sum these counts with BDG2 as a deduplicated building fleet.",
                                "Monthly meters support baselines and screening, not hourly HVAC control or causal savings validation.",
                                "City weather proxy; no property microclimate or indoor conditions.",
                                "Energy timestamps have no declared timezone; month labels retained without UTC conversion.",
                                "Catalog states EPSG:3857 but response coordinates appear geographic; coordinates not normalized.",
                                "API data may contain gaps and be revised. Zero values require review.",
                                "No holdout split created; split by property and time before ML evaluation."]}
    save_json(output / "helsinki_manifest.json", manifest)
    report = "# Helsinki public energy extraction — v0.1\n\n"
    report += f"Period: {months[0]}–{months[-1]}. {len(source_properties):,} raw catalog rows collapse to {len(names):,} unique API property-location names, with {manifest['linked_building_codes_unique']:,} distinct linked building codes. These are not confirmed unique physical properties. Meters remain property-level.\n\n"
    report += f"Positive heat in {manifest['properties_with_positive_heat']:,} property locations; positive electricity in {manifest['properties_with_positive_electricity']:,}.\n\n"
    report += f"Fully positive {len(months)}-month series: heat {manifest['properties_with_full_positive_heat']:,}; electricity {manifest['properties_with_full_positive_electricity']:,}.\n\n"
    report += f"Energy grid: {len(energy):,} rows; quality counts: {manifest['energy_quality']}. Missing rows are explicit placeholders, not extracted measurements.\n\n"
    report += f"Weather: {len(weather):,} hourly temperature rows, {manifest['weather_complete_months']}/{len(months)} fully valid months. Station 100971, Helsinki Kaisaniemi. Monthly averages use valid hours only; check coverage before use.\n\n"
    report += f"Requests/errors: {len(assets)} downloaded or verified cached assets / {len(errors)} request or validation errors. See manifest for details.\n\n"
    report += "## Benefits\n\nLocal measured heating/electricity baselines, peer-group screening with use/area metadata, weather sensitivity and Qorina ingestion tests. Not client calibration or proof of energy savings.\n\n"
    report += "## Limitations\n\n" + "\n".join("- " + note for note in manifest["limitations"])
    report += "\n\n## Reproduce\n\nPython 3.10+ (standard library). Run `python3 acquire_helsinki.py --output data/helsinki-v0.1`. Requests are sequential, bounded, retried by the shared download helper, and cached with SHA256 receipts. Raw API payloads and individual download receipts are included.\n\n"
    report += "## Attribution / sources\n\nCity of Helsinki / Nuuka open API, CC BY 4.0: " + CATALOG + "\n\nFinnish Meteorological Institute, CC BY 4.0: https://en.ilmatieteenlaitos.fi/open-data-licence\n"
    (output / "HELSINKI_REPORT-v0.1.md").write_text(report, encoding="utf-8")
    print(json.dumps({key: value for key, value in manifest.items() if key not in {"assets", "out_of_roster_records_excluded"}}, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/helsinki-v0.1"))
    parser.add_argument("--start-year", type=int, default=2023)
    parser.add_argument("--end-year", type=int, default=2025)
    args = parser.parse_args()
    if not 2015 <= args.start_year <= args.end_year < datetime.now(LOCAL).year:
        parser.error("Use complete years from 2015 through last year")
    run(args.output, args.start_year, args.end_year)
