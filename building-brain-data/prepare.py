"""Prepare separate, provenance-checked public-data research benchmarks."""

import argparse
import csv
import hashlib
import io
import json
import re
import stat
import zipfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from extract import FIELDS, numeric_value, positive_integer, save_json


BOILER_SIGNALS = [
    "BOI_FLOW_1", "BOI_FLOW_2", "BOI_GAS_CSUM_1", "BOI_GAS_CSUM_2",
    "BOI_RW_TEMP_1", "BOI_RW_TEMP_2", "BOI_STA_1", "BOI_STA_2",
    "BOI_SW_TEMP_1", "BOI_SW_TEMP_2", "HWL_DP", "HWL_DPSPT",
    "HWL_RW_TEMP", "HWL_SW_TEMP", "OA_TEMP", "PM_POW_1", "PM_POW_2",
    "PM_SPD_1", "PM_SPD_2", "PM_STA_1", "PM_STA_2", "SEC_POW",
]
EXCLUDED_FEATURES = {
    "PM_POW_1": "Documented scenario-specific missingness can leak fault labels",
    "PM_POW_2": "Documented scenario-specific missingness can leak fault labels",
    "HWL_DPSPT": "PDF describes temperature, but Brick identifies pressure setpoint; unresolved",
}


def sha256(path):
    with Path(path).open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def checked_asset(data, asset):
    path = data / asset["file"]
    if sha256(path) != asset["sha256"]:
        raise ValueError(f"Source checksum changed: {asset['file']}")
    return path


def split_for(timestamp):
    moment = datetime.fromisoformat(timestamp)
    if moment.tzinfo is not None:
        raise ValueError("Expected original naive dataset time")
    validation = datetime(moment.year, 10, 1)
    test = datetime(moment.year, 12, 1)
    for boundary in (validation, test):
        if boundary - timedelta(hours=24) <= moment < boundary:
            return "purge"
    if moment < validation:
        return "train"
    return "validation" if moment < test else "test"


def time_quality(timestamp, zone_name):
    moment = datetime.fromisoformat(timestamp)
    try:
        zone = ZoneInfo(zone_name)
    except (ZoneInfoNotFoundError, ValueError):
        return "unknown_timezone"
    first = moment.replace(tzinfo=zone, fold=0)
    second = moment.replace(tzinfo=zone, fold=1)
    if first.utcoffset() == second.utcoffset():
        return "local_unconverted"
    round_trip = first.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
    return "dst_nonexistent" if round_trip != moment else "dst_ambiguous"


def atomic_csv(path, fields, rows):
    temporary = path.with_suffix(path.suffix + ".tmp")
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    try:
        with temporary.open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
                count += 1
        if not count:
            raise ValueError("No records selected")
        temporary.replace(path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return {"rows": count, "bytes": path.stat().st_size, "sha256": sha256(path)}


def prepare_meter(data, output, building_count):
    manifest = json.loads((data / "bdg_manifest.json").read_text())
    assets = {Path(asset["file"]).name: asset for asset in manifest["assets"]}
    meter = checked_asset(data, assets["gas_cleaned.csv"])
    metadata_path = checked_asset(data, assets["metadata.csv"])
    with metadata_path.open(newline="", encoding="utf-8") as source:
        metadata = {row["building_id"]: row for row in csv.DictReader(source)}
    observed = Counter()
    positive = Counter()
    training_hours = 0
    with meter.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        for row in reader:
            if not "2016-01-01" <= row["timestamp"] < "2016-09-30":
                continue
            training_hours += 1
            for building in reader.fieldnames[1:]:
                value, quality = numeric_value(row[building])
                if quality == "ok":
                    observed[building] += 1
                    positive[building] += value > 0
    eligible = [building for building in observed
                if observed[building] / training_hours >= .95 and positive[building] >= 168]
    selected = sorted(eligible, key=lambda building: (-observed[building], building))[:building_count]
    if len(selected) < building_count:
        raise ValueError("Not enough eligible buildings with training-period observations")
    quality_counts, splits, times = Counter(), Counter(), Counter()
    buildings = {building: {"rows": 0, "missing": 0, "minimum": None, "maximum": None}
                 for building in selected}
    def rows():
        with meter.open(newline="", encoding="utf-8") as source:
            previous = None
            for row in csv.DictReader(source):
                if not "2016-01-01" <= row["timestamp"] < "2017-01-01":
                    continue
                moment = datetime.fromisoformat(row["timestamp"])
                if previous is not None and moment - previous != timedelta(hours=1):
                    raise ValueError("BDG source has unexpected timestamp cadence")
                previous = moment
                for building in selected:
                    value, quality = numeric_value(row[building])
                    zone = metadata[building].get("timezone") or "unknown"
                    timestamp_quality = time_quality(row["timestamp"], zone)
                    split = split_for(row["timestamp"])
                    quality_counts[quality] += 1
                    splits[split] += 1
                    times[timestamp_quality] += 1
                    summary = buildings[building]
                    summary["rows"] += 1
                    summary["missing"] += quality != "ok"
                    if quality == "ok":
                        summary["minimum"] = value if summary["minimum"] is None else min(value, summary["minimum"])
                        summary["maximum"] = value if summary["maximum"] is None else max(value, summary["maximum"])
                    yield dict(source="bdg2", data_kind="measured", building_or_station=building,
                               timestamp=row["timestamp"], time_basis="source_local_unconverted",
                               timezone=zone, signal="gas", value=value, unit="unknown",
                               quality=quality, time_quality=timestamp_quality, split=split)
    result = atomic_csv(output / "bdg2_gas_2016_research.csv", FIELDS + ["time_quality", "split"], rows())
    selected_meta = [metadata[building] for building in selected]
    atomic_csv(output / "selected_buildings.csv", list(selected_meta[0]), iter(selected_meta))
    result.update(quality_counts=dict(quality_counts), split_counts=dict(splits),
                  time_quality_counts=dict(times), building_statistics=buildings,
                  selection={"buildings": selected, "year": 2016, "training_hours": training_hours,
                             "criterion": "Training-only >=95% numeric and >=168 positive hours; completeness then ID"},
                  source_revision=manifest["revision"], source_assets=list(assets.values()),
                  unit_status="unknown; no physical energy totals or savings calculations")
    return result


def safe_members(archive, maximum_expanded=3 * 1024 ** 3):
    members = archive.infolist()
    if len(members) > 100 or sum(member.file_size for member in members) > maximum_expanded:
        raise ValueError("Archive exceeds member/expanded-size bounds")
    names = set()
    for member in members:
        path = PurePosixPath(member.filename)
        if path.is_absolute() or ".." in path.parts or "\\" in member.filename:
            raise ValueError("Unsafe archive path")
        if stat.S_ISLNK(member.external_attr >> 16):
            raise ValueError("Archive symlinks rejected")
        if member.filename.casefold() in names:
            raise ValueError("Duplicate archive member")
        names.add(member.filename.casefold())
    return members


def scenario_label(filename):
    stem = Path(filename).stem
    if stem == "BoilerPlant":
        return {"fault_type": "fault_free", "fault_intensity": "NA", "is_fault": 0}
    if stem == "BoilerPlant_boiler_PI":
        return {"fault_type": "controller_inappropriate_tuning", "fault_intensity": "NA", "is_fault": 1}
    match = re.fullmatch(r"BoilerPlant_(boiler_bias|hot_water_temp_bias|hot_water_pressure_bias|boiler_foul)_(-?\d+)", stem)
    if not match:
        raise ValueError(f"Undocumented fault filename: {filename}")
    fault, intensity = match.groups()
    allowed = {"boiler_bias": {-4, -2, 2, 4}, "hot_water_temp_bias": {-4, -2, 2, 4},
               "hot_water_pressure_bias": {-20, -10, 10, 20}, "boiler_foul": {65, 80, 95}}
    if int(intensity) not in allowed[fault]:
        raise ValueError("Undocumented fault intensity")
    unit = "degC_bias" if fault in {"boiler_bias", "hot_water_temp_bias"} else "percent_bias"
    if fault == "boiler_foul":
        unit = "percent_heat_transfer_coefficient_remaining"
    return {"fault_type": fault, "fault_intensity": f"{int(intensity)} {unit}", "is_fault": 1}


def signal_unit(signal):
    if signal == "HWL_DPSPT":
        return "unknown_documentation_conflict"
    if "TEMP" in signal:
        return "degF"
    if "FLOW" in signal:
        return "GPM"
    if "STA" in signal:
        return "binary"
    if "SPD" in signal:
        return "ratio_0_1"
    if signal == "HWL_DP":
        return "inH2O"
    return "kW"


def prepare_boiler(data, output):
    manifest = json.loads((data / "lbnl_archive_manifest.json").read_text())
    asset = next(asset for asset in manifest["assets"] if asset["file"].endswith("boiler_scenarios.zip"))
    archive_path = checked_asset(data, asset)
    summaries, labels = [], []
    fields = ["source", "data_kind", "scenario_id", "source_member", "timestamp", "time_basis",
              "timezone", "split", "fault_type", "fault_intensity", "is_fault", "missing_signals",
              "invalid_signals"] + BOILER_SIGNALS
    def rows():
        with zipfile.ZipFile(archive_path) as archive:
            members = [member for member in safe_members(archive) if member.filename.endswith(".csv")]
            if len(members) != 17:
                raise ValueError("Expected 17 documented boiler scenarios")
            for member in sorted(members, key=lambda member: member.filename):
                label = scenario_label(member.filename)
                scenario = Path(member.filename).stem
                labels.append(dict(scenario_id=scenario, source_member=member.filename, **label))
                counts, missing_counts, splits = Counter(), Counter(), Counter()
                source_rows, retained = 0, 0
                with archive.open(member) as binary, io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as source:
                    reader = csv.DictReader(source)
                    if reader.fieldnames != ["Datetime"] + BOILER_SIGNALS:
                        raise ValueError(f"Unexpected signal schema: {member.filename}")
                    previous = None
                    for row in reader:
                        source_rows += 1
                        moment = datetime.fromisoformat(row["Datetime"])
                        if moment.tzinfo is not None or moment.year != 2018:
                            raise ValueError("Unexpected simulation timestamp")
                        if previous is not None and moment - previous != timedelta(minutes=1):
                            raise ValueError("Unexpected simulation cadence/duplicate timestamp")
                        previous = moment
                        if moment.minute or moment.second:
                            continue
                        retained += 1
                        missing, invalid, values = [], [], {}
                        for signal in BOILER_SIGNALS:
                            value, quality = numeric_value(row[signal])
                            values[signal] = value
                            counts[quality] += 1
                            if quality == "missing":
                                missing.append(signal)
                                missing_counts[signal] += 1
                            elif quality == "invalid":
                                invalid.append(signal)
                        split = split_for(row["Datetime"])
                        splits[split] += 1
                        yield dict(source="lbnl_fdd_boiler", data_kind="simulation", scenario_id=scenario,
                                   source_member=member.filename, timestamp=row["Datetime"],
                                   time_basis="simulation_calendar_unconverted", timezone="unknown",
                                   split=split, missing_signals=";".join(missing), invalid_signals=";".join(invalid),
                                   **label, **values)
                summaries.append(dict(scenario_id=scenario, source_rows=source_rows, retained_rows=retained,
                                      quality_counts=dict(counts), missing_by_signal=dict(missing_counts),
                                      split_counts=dict(splits), source_member_crc32=f"{member.CRC:08x}"))
                print(f"Prepared {scenario}: {retained} hourly snapshots", flush=True)
    result = atomic_csv(output / "lbnl_boiler_hourly_research.csv", fields, rows())
    atomic_csv(output / "boiler_scenarios.csv", ["scenario_id", "source_member", "fault_type", "fault_intensity", "is_fault"], iter(labels))
    save_json(output / "boiler_signal_dictionary.json", {
        "source": "LBNL boiler guide Table 2 and companion Brick schema",
        "signals": {signal: {"unit": signal_unit(signal), "model_feature": signal not in EXCLUDED_FEATURES}
                    for signal in BOILER_SIGNALS},
        "excluded_features": EXCLUDED_FEATURES,
        "label_source": "Guide Table 4, exact filename mapping; constant per scenario, not a fault onset label",
        "label_columns_not_features": ["scenario_id", "source_member", "fault_type", "fault_intensity", "is_fault", "missing_signals", "invalid_signals"],
        "default_features": [signal for signal in BOILER_SIGNALS if signal not in EXCLUDED_FEATURES],
    })
    result.update(source_asset=asset, scenarios=summaries, sampling="Exact hour snapshots; not hourly averages",
                  source_kind="simulation", license_status="review_required", partial_dataset=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--buildings", type=positive_integer, default=10)
    args = parser.parse_args()
    output = args.data / "prepared"
    output.mkdir(parents=True, exist_ok=True)
    result = {"preparation_version": "0.2.0", "prepared_at": datetime.now(timezone.utc).isoformat(),
              "bdg2": prepare_meter(args.data, output, args.buildings),
              "lbnl_boiler": prepare_boiler(args.data, output),
              "split_policy": "Per source year: Jan-Sep train, Oct-Nov validation, Dec test; purge preceding 24h at both boundaries",
              "warnings": ["Sources are separate benchmarks, not a joined client dataset",
                           "Exclude purge and flagged DST records before modelling",
                           "Split before constructing windows; maximum lookback+horizon 24h for this purge",
                           "All boiler scenarios share Chicago TMY forcing; splits are aligned across scenarios",
                           "Chronological splits test known simulated scenarios, not unseen buildings or fault severities",
                           "Sensor units are preserved; no imputation, unit conversion, savings or control claims"]}
    result["output_assets"] = [{"file": str(path.relative_to(args.data)), "bytes": path.stat().st_size,
                                "sha256": sha256(path)} for path in sorted(output.iterdir())
                               if path.is_file() and path.suffix in {".csv", ".json"}]
    save_json(args.data / "preparation_manifest.json", result)
    report = ("# Preparation report v0.2\n\n"
              f"Prepared at {result['prepared_at']}\n\n"
              f"- BDG2: {result['bdg2']['rows']:,} hourly gas records, {args.buildings} measured buildings, year 2016.\n"
              f"- Gas quality: {result['bdg2']['quality_counts']}. Units unresolved.\n"
              f"- Time flags: {result['bdg2']['time_quality_counts']}.\n"
              f"- Boiler: {result['lbnl_boiler']['rows']:,} hourly snapshots across 17 simulated scenarios and 22 sensors, year 2018.\n"
              "- Complete 317,766,502-byte boiler archive downloaded locally; distribution bundle contains prepared snapshots, not the large archive.\n"
              "- Source CSV members streamed to EOF (ZIP CRC checked), one-minute cadence checked; no archive scripts run.\n"
              "- Scenario labels follow Table 4 of the source guide. Eight scenarios lack both pump-power signals.\n"
              "- 19 default boiler features: exclude two label-leaking pump-power columns and ambiguous HWL_DPSPT.\n"
              f"- Gas split counts: {result['bdg2']['split_counts']}.\n\n"
              "## Modelling gates\n\n" + "\n".join(f"- {warning}" for warning in result["warnings"]) +
              "\n- Missingness itself can reveal synthetic scenario identity: audit feature masks; never use missing/invalid flags as fault predictors.\n"
              "- Licence review remains required for LBNL/FMI commercial reuse. Public availability is not licence clearance.\n"
              "- BOPTEST live simulation remains unexecuted; prior discovery recorded a TLS certificate failure.\n"
              "- No model was fitted and no client system was contacted.\n\n"
              "See DATASET_CARDS.md and the JSON manifests for provenance, attribution and limitations.\n")
    weather_manifest = args.data / "weather-week/weather_manifest.json"
    if weather_manifest.exists():
        weather = json.loads(weather_manifest.read_text())
        report += (f"\n## Independent FMI weather week\n\n"
                   f"{weather['quality']['rows']:,} signal observations; quality counts: "
                   f"{weather['quality']['quality_counts']}. Kept separate from both benchmarks.\n")
    (output / "PREPARATION_REPORT-v0.2.md").write_text(report, encoding="utf-8")
    print(json.dumps({"bdg2_rows": result["bdg2"]["rows"], "boiler_rows": result["lbnl_boiler"]["rows"]}, indent=2))


if __name__ == "__main__":
    main()
