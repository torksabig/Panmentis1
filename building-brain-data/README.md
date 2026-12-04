# Building Brain Data — extraction and preparation v0.2

Python 3.11+; standard library only. This standalone project does not modify the company-brain backend. It bootstraps Qorina research with public data, not client-specific claims.

## Why these sources help

| Source | Benefit | Boundary |
|---|---|---|
| Building Data Genome 2 | Real meter histories for forecast prototypes, consumption baselines and anomaly screening | Hourly historical data; not a complete HVAC sensor/control dataset or evidence of client savings |
| FMI | Finnish outdoor temperature, humidity and wind for heating-demand context | Not indoor conditions or energy consumption; historical BDG buildings must not be paired with Helsinki weather blindly |
| LBNL FDD | Equipment fault examples and labelled evaluation datasets | Mixed simulation/lab/field provenance; inspect each dataset's signals, labels and licence |
| BOPTEST | Repeatable virtual buildings for testing control policies safely | Simulation results are not real-building savings; this engine only discovers testcases |

## Run

Run these commands from this directory:

```sh
python3 -m unittest discover -s tests -v
python3 extract.py discover --output data
python3 extract.py bdg --meter gas --hours 168 --buildings 3 --output data
python3 extract.py weather --place Helsinki --start 2024-01-01T00:00:00Z --end 2024-01-01T23:00:00Z --output data
```

BDG extraction downloads the COMPLETE chosen cleaned meter asset and metadata, pinned to a Git commit and verified against upstream Git-LFS SHA256. It normalizes only the requested first rows/building columns. Default per-file bound is 32 MiB. Larger assets require an explicit `--max-bytes` increase; do not start with the full electricity corpus. Downloads use timeouts, bounded retries, atomic publication and SHA256 manifests. LFS pointers are rejected rather than mistaken for data. Reruns refresh/replace only this command's output files; there is no resumable or incremental scheduler in v0.1.

Weather requests are capped at seven days, use hourly steps and retrieve temperature (`t2m`, degC), humidity (`rh`, percent) and wind speed (`ws_10min`, m/s). FMI errors and empty observations fail visibly. Use a different output directory for separate runs/windows you want to keep.

`discover` saves official catalogue responses, follows at most ten LBNL dataset pages, records ZIP/PDF links, and reports access errors without disguising them as successful data downloads. It does not itself download FDD archives or run BOPTEST. The separate reviewed boiler adapter below downloads and prepares the selected simulated boiler dataset. No website protection is bypassed.

## Prepared research datasets

```sh
python3 acquire_boiler.py --data data
python3 prepare.py --data data --buildings 10
python3 extract.py weather --place Helsinki --start 2024-01-01T00:00:00Z --end 2024-01-07T23:00:00Z --output data/weather-week
```

`acquire_boiler.py` retrieves the guide, Brick metadata and complete 318 MB scenario ZIP from the official LBNL host. Cached assets must pass checksum verification; `--refresh` downloads again. `prepare.py` checks source hashes and cadence, selects ten BDG gas buildings using only the training period, and streams all seventeen boiler CSV members to EOF. It retains hourly snapshots, not hourly averages. The large boiler ZIP is excluded from the delivery bundle: re-download it with the acquisition command before rerunning preparation. The complete BDG gas asset is included.

Prepared outputs contain 87,840 measured gas records and 148,903 simulated boiler snapshots. The independent weather week contains 504 observations (two missing). Read `DATASET_CARDS.md`, `EXPERIMENT_PLAN.md` and `data/prepared/PREPARATION_REPORT-v0.2.md` before modelling. `STARTER_REPORT.md` describes only the earlier v0.1 sample, not this expanded preparation.

## Outputs and semantics

- `raw/`: original asset bytes, upstream BDG licence and commit metadata.
- `normalized/`: CSV rows with source, real/simulated kind, station/building, original timestamp, time basis, timezone, signal, value, unit and quality.
- `*_manifest.json`: provenance, exact URLs, retrieval times, hashes, selection bounds and basic quality counts.
- Missing, invalid and nonfinite numeric values remain blank with flags; no interpolation or fabricated measurements.
- BDG local timestamps are NOT relabelled UTC. Metadata timezone is retained. DST ambiguities remain unresolved; handle them before time-aligned training.
- BDG meter units default to `unknown`. Supply `--unit` only after checking upstream definitions. No conversion is performed.
- Quality checks count rows, missing/invalid values and duplicate keys; they are not a complete physical-plausibility, cadence or sensor-calibration audit.

## Starter extraction

The delivered `data/` contains a real BDG gas sample (first three meter columns, first 168 timestamps) and an independent one-day Helsinki weather sample. These are ingestion examples, NOT a joined training dataset. Manifests identify what was retrieved and any unavailable catalogues.

## Responsible reuse

BDG2 is published by the Building Data Genome authors / buds-lab under the upstream Creative Commons Attribution-ShareAlike licence included in `data/raw/bdg2/LICENSE`. Retain attribution, source URL and licence when redistributing data/derivatives. Engine code and upstream data are separate works. Review FMI terms and each FDD/BOPTEST asset's licence before commercial redistribution; public availability is not automatic permission. This package does not resolve model-training licence questions.

Use this to test ingestion, forecasting and diagnostics. Later collect a consenting pilot building's temperatures, setpoints, occupancy/schedules and equipment telemetry for calibration, shadow-mode evaluation and safe control validation. Do not infer savings or deploy live HVAC control from these samples.
