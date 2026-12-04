"""Stream a provenance-checked BDG2 electricity fleet into compact research files."""

import argparse
import csv
import gzip
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from extract import numeric_value, positive_integer, save_json
from prepare import atomic_csv, checked_asset, sha256, split_for, time_quality


def meter_hours(path, start, end):
    expected = start
    with path.open(newline="", encoding="utf-8") as source:
        reader = csv.reader(source)
        header = next(reader)
        buildings = header[1:]
        if not buildings or len(buildings) != len(set(buildings)):
            raise ValueError("Missing or duplicate building columns")
        for row in reader:
            if len(row) != len(header):
                raise ValueError("Malformed meter row")
            moment = datetime.fromisoformat(row[0])
            if moment.tzinfo is not None:
                raise ValueError("Expected original local naive timestamps")
            if not start <= moment < end:
                continue
            if moment != expected:
                raise ValueError(f"Non-hourly, duplicate or missing timestamp: {row[0]}")
            yield row[0], buildings, row[1:]
            expected += timedelta(hours=1)
    if expected != end:
        raise ValueError("Incomplete requested calendar range")


def reading(raw):
    value, quality = numeric_value(raw)
    if quality == "ok" and float(value) < 0:
        return "", "negative_rejected"
    return value, quality


def write_report(report, output):
    slots = report["building_hour_slots"]
    observed = report["observed_readings"]
    lines = [
        "# Qorina public building fleet — v0.3", "",
        f"- Distinct measured electricity buildings: **{report['distinct_buildings']:,}**",
        f"- Source period: {report['start_inclusive']} to {report['end_exclusive']} (exclusive)",
        f"- Hourly timestamps per building: {report['timestamps_per_building']:,}",
        f"- Building-hour slots: {slots:,}",
        f"- Valid observed readings: **{observed:,}** ({observed / slots:.2%} coverage)",
        f"- Empty/rejected slots: {slots - observed:,}; no imputation",
        f"- Sites represented: {len(report['site_counts'])}",
        f"- Training-quality eligible source buildings: {report['selection']['eligible_buildings']:,}",
        "", "## Sites", "",
        *[f"- {site}: {count:,} buildings" for site, count in sorted(report["site_counts"].items())],
        "", "## Evaluation windows", "",
        *[f"- {split}: {count:,} timestamps" for split, count in report["split_timestamp_counts"].items()],
        "", "## Uses and boundaries", "",
        "Use for electricity forecasting baselines, cross-building experiments, metadata retrieval and data-quality tooling.",
        "This is historical, public, source-cleaned electricity data — not 1,000 heating systems, client telemetry, fault ground truth or evidence of control savings.",
        "Selection is quality-first, not a representative random sample. Cleaned upstream data can use wider time context; use raw data before claiming leakage-free online evaluation.",
        "Timestamps retain source-local conventions. DST flags are provided; no UTC conversion or unrelated weather join is performed.",
        "", "## Provenance and reuse", "",
        f"- Paper: {report['citation']}",
        f"- Pinned upstream revision: `{report['revision']}`",
        "- Source: https://github.com/buds-lab/building-data-genome-project-2",
        "- Upstream licence: CC BY-SA 4.0; retain attribution and review ShareAlike obligations before redistribution/product integration.",
        "- Modifications: selected columns, compressed export, invalid-value rejection, quality reports and evaluation splits.",
        "- Source and output hashes are recorded in `fleet_manifest-v0.3.json`.", "",
    ]
    path = output / "FLEET_REPORT-v0.3.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return {"sha256": sha256(path), "bytes": path.stat().st_size}


def select_buildings(path, metadata, count, start, training_end, coverage=0.95):
    observed = Counter()
    positive = Counter()
    hours = 0
    for timestamp, buildings, values in meter_hours(path, start, training_end):
        hours += 1
        for building, raw in zip(buildings, values):
            value, quality = reading(raw)
            if quality == "ok":
                observed[building] += 1
                positive[building] += float(value) > 0
    eligible = [building for building in observed
                if building in metadata and metadata[building]["electricity"] == "Yes"
                and observed[building] / hours >= coverage
                and positive[building] >= 168]
    selected = sorted(eligible, key=lambda building: (-observed[building], building))[:count]
    if len(selected) != count:
        raise ValueError(f"Only {len(eligible)} buildings meet the training quality gate; requested {count}")
    return selected, observed, positive, hours, len(eligible)


def prepare_fleet(data, output, count=1000, start=datetime(2016, 1, 1),
                  end=datetime(2018, 1, 1), training_end=datetime(2016, 9, 30)):
    if count < 1 or not start < training_end <= end:
        raise ValueError("Invalid fleet size or date range")
    manifest = json.loads((data / "fleet_source_manifest.json").read_text())
    assets = {Path(asset["file"]).name: asset for asset in manifest["assets"]}
    meter = checked_asset(data, assets["electricity_cleaned.csv"])
    metadata_path = checked_asset(data, assets["metadata.csv"])
    checked_asset(data, assets["LICENSE"])
    with metadata_path.open(newline="", encoding="utf-8") as source:
        metadata_rows = list(csv.DictReader(source))
    metadata = {row["building_id"]: row for row in metadata_rows}
    if len(metadata) != len(metadata_rows):
        raise ValueError("Duplicate metadata building IDs")
    selected, observed, positive, training_hours, eligible = select_buildings(
        meter, metadata, count, start, training_end)
    output.mkdir(parents=True, exist_ok=True)
    stats = {building: Counter() for building in selected}
    zones = sorted({metadata[building]["timezone"] for building in selected})
    time_flags = []
    splits = []
    split_counts = Counter()
    path = output / f"bdg2_electricity_{count}_buildings.csv.gz"
    temporary = path.with_suffix(path.suffix + ".tmp")
    total_hours = 0
    try:
        with gzip.open(temporary, "wt", encoding="utf-8", newline="", compresslevel=6) as target:
            writer = csv.writer(target)
            writer.writerow(["timestamp", *selected])
            indexes = None
            for timestamp, buildings, values in meter_hours(meter, start, end):
                if indexes is None:
                    positions = {building: index for index, building in enumerate(buildings)}
                    indexes = [positions[building] for building in selected]
                prepared = []
                split = split_for(timestamp) if timestamp[:4] == str(start.year) else "heldout_year"
                split_counts[split] += 1
                splits.append({"timestamp": timestamp, "split": split})
                for building, index in zip(selected, indexes):
                    value, quality = reading(values[index])
                    prepared.append(value)
                    stats[building][quality] += 1
                    stats[building][f"{split}_{quality}"] += 1
                    if quality == "ok":
                        amount = float(value)
                        stats[building]["zero_hours"] += amount == 0
                        if "min_value" not in stats[building] or amount < stats[building]["min_value"]:
                            stats[building]["min_value"] = amount
                        if "max_value" not in stats[building] or amount > stats[building]["max_value"]:
                            stats[building]["max_value"] = amount
                writer.writerow([timestamp, *prepared])
                for zone in zones:
                    flag = time_quality(timestamp, zone)
                    if flag != "local_unconverted":
                        time_flags.append({"timestamp": timestamp, "timezone": zone, "time_quality": flag})
                total_hours += 1
        temporary.replace(path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    artifacts = {path.name: {"rows": total_hours, "building_columns": count,
                            "bytes": path.stat().st_size, "sha256": sha256(path)}}
    metadata_name = "fleet_building_metadata.csv"
    artifacts[metadata_name] = atomic_csv(output / metadata_name, list(metadata_rows[0]),
                                        (metadata[building] for building in selected))
    artifacts["fleet_splits.csv"] = atomic_csv(output / "fleet_splits.csv", ["timestamp", "split"], splits)
    flag_path = output / "fleet_time_flags.json"
    save_json(flag_path, {"time_basis": "original_local_naive_unconverted", "flags": time_flags})
    artifacts[flag_path.name] = {"sha256": sha256(flag_path), "bytes": flag_path.stat().st_size}
    report = {
        "engine_version": "0.3.0", "source": "BDG2", "source_kind": "measured_cleaned",
        "revision": manifest["revision"], "citation": manifest["citation"],
        "source_assets": manifest["assets"], "distinct_buildings": len(selected),
        "timestamps_per_building": total_hours, "building_hour_slots": total_hours * count,
        "observed_readings": sum(stats[building]["ok"] for building in selected),
        "start_inclusive": start.isoformat(), "end_exclusive": end.isoformat(),
        "selection": {"training_end_exclusive": training_end.isoformat(),
                      "training_hours": training_hours, "minimum_training_coverage": 0.95,
                      "minimum_positive_training_hours": 168, "eligible_buildings": eligible,
                      "ranking": "training coverage descending, building ID ascending",
                      "future_readings_used_for_selection": False},
        "time_basis": "original_local_naive_unconverted", "unit": "kWh_hourly_sum",
        "unit_reference": "https://pmc.ncbi.nlm.nih.gov/articles/PMC7591488/",
        "upstream_cleaning": "Outliers and electricity zero readings removed by the source authors",
        "missing_values_imputed": False, "split_timestamp_counts": dict(split_counts),
        "primary_usage_counts": dict(Counter(metadata[building]["primaryspaceusage"] for building in selected)),
        "site_counts": dict(Counter(metadata[building]["site_id"] for building in selected)),
        "timezone_counts": dict(Counter(metadata[building]["timezone"] for building in selected)),
        "building_quality": {building: {"training_observed": observed[building],
                                        "training_positive": positive[building], **dict(stats[building])}
                             for building in selected},
        "artifacts": artifacts,
    }
    quality_fields = ["building_id", "observed_hours", "unusable_hours", "coverage_fraction",
                      "training_observed_hours", "training_positive_hours", "zero_hours", "minimum", "maximum"]
    artifacts["fleet_quality_summary.csv"] = atomic_csv(output / "fleet_quality_summary.csv", quality_fields, (
        {"building_id": building, "observed_hours": stats[building]["ok"],
         "unusable_hours": total_hours - stats[building]["ok"],
         "coverage_fraction": stats[building]["ok"] / total_hours,
         "training_observed_hours": observed[building], "training_positive_hours": positive[building],
         "zero_hours": stats[building]["zero_hours"], "minimum": stats[building].get("min_value", ""),
         "maximum": stats[building].get("max_value", "")}
        for building in selected))
    artifacts["FLEET_REPORT-v0.3.md"] = write_report(report, output)
    save_json(output / "fleet_manifest-v0.3.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=Path("data/fleet-v0.3"))
    parser.add_argument("--buildings", type=positive_integer, default=1000)
    args = parser.parse_args()
    report = prepare_fleet(args.data, args.output, args.buildings)
    print(json.dumps({key: report[key] for key in ["distinct_buildings", "timestamps_per_building",
                                                "building_hour_slots", "observed_readings", "site_counts"]}, indent=2))


if __name__ == "__main__":
    main()
