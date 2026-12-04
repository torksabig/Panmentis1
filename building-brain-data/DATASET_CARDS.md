# Public building intelligence — dataset cards

These are three separate research assets, not client telemetry and not a merged training table. Public data helps build ingestion, feature engineering, forecasting baselines and diagnostic evaluation before a pilot supplies real building context. It cannot establish Qorina savings, optimal setpoints or safe live control.

## 1. BDG2 measured gas benchmark

- Source: https://github.com/buds-lab/building-data-genome-project-2 ; exact Git revision and upstream LFS hashes in `data/bdg_manifest.json`.
- Attribution: Building Data Genome Project 2 authors / buds-lab. Retain the upstream Creative Commons Attribution-ShareAlike 4.0 licence in `data/raw/bdg2/LICENSE` and source attribution with derivatives.
- Prepared file: `data/prepared/bdg2_gas_2016_research.csv`; 87,840 hourly records, ten buildings, leap year 2016. Selection ranks training-period completeness, requiring at least 95% valid readings and 168 positive hours; selected metadata is preserved separately.
- Benefit: consumption-pattern forecasts, missing-data tests and anomaly-screening prototypes using measured—not simulated—histories.
- Limits: gas units are unresolved and remain `unknown`; do not report kWh, savings or monetary totals. Buildings are not confirmed to match Qorina's target market. Dataset timestamps are naive local times; timezone metadata is retained, not converted. DST ambiguity/nonexistent times are flagged. Cleaned data may already include upstream processing; it is not untouched raw sensor telemetry.
- No Helsinki weather join: geography and years do not match. A legitimate weather join needs source location, station, correct historical year and resolved time basis.

## 2. LBNL simulated boiler diagnostic benchmark

- Official page: https://faultdetection.lbl.gov/dataset/simulated-boiler-plant/ ; citation: Lawrence Berkeley National Laboratory, LBNL FDD Data Sets, https://dx.doi.org/10.25984/1881324 . Guide and archive links/hashes are retained in the manifests.
- Prepared file: `data/prepared/lbnl_boiler_hourly_research.csv`; 148,903 hourly snapshots, seventeen scenarios (sixteen faulty, one fault-free), 22 sensor columns. Each scenario contributes 8,759 hours. The source starts at 01:00 on 1 January 2018; the first hour is absent by design.
- Provenance: simulated boiler plant with Chicago typical-meteorological-year forcing, not observed 2018 Chicago weather. The shared simulation calendar is retained; timezone is unknown. All scenarios share forcing and are not seventeen independent buildings.
- Labels: scenario-level labels from guide Table 4, constant over the run. Faults include boiler and hot-water-loop temperature sensor biases, pressure sensor bias, reduced boiler heat transfer and inappropriate PI tuning. Fouling labels mean 65/80/95% heat-transfer coefficient remaining—not percent fouled. No inferred fault-onset labels.
- Units: source guide Table 2 supplies degF, GPM, kW, inches of water and status/speed ratios. Gas-consumption-named signals are documented in kW: treat them as power. Hourly snapshots are not hourly means and should not be integrated as exact energy totals.
- Leakage gate: both pump-power signals are absent in eight fault scenarios. Exclude `PM_POW_1` and `PM_POW_2` from default modelling, and never use missingness/invalid flags, scenario IDs, filenames, labels or intensity as predictors.
- Documentation conflict: `HWL_DPSPT` is described as temperature in the PDF but differential-pressure setpoint in Brick. Keep its unit unresolved and exclude it. The remaining 19 signals form the default allowlist in `boiler_signal_dictionary.json`; audit any additional missingness and physical plausibility before fitting.
- Benefit: implement ingestion and labelled diagnostic comparisons; inspect equipment topology with the preserved Brick metadata. This does not validate real-fault performance or safe control.
- Reuse status: licence review required. The available guide disclaimer is not an explicit permissive data licence; do not treat public access as commercial clearance. Maintain citation and check the original dataset terms before external redistribution or training.
- Distribution: the full 317,766,502-byte ZIP was downloaded and all CSV members streamed to EOF with ZIP CRC and one-minute cadence checks. The delivery excludes that bulky ZIP but includes derived snapshots, the original guide and small Brick archive. Reacquire original bytes using `acquire_boiler.py`.

## 3. Independent FMI Helsinki weather week

- Source: FMI WFS, Helsinki Kaisaniemi station 100971, 1–7 January 2024 UTC. Exact request, retrieval time, hash and quality counts: `data/weather-week/weather_manifest.json`.
- Prepared file: `data/weather-week/normalized/fmi_weather.csv`; 504 hourly signal observations (168 hours × three signals), 502 valid and two missing, no duplicate keys.
- Signals: temperature degC, relative humidity %, wind speed m/s. Missing measurements remain blank with flags; no interpolation.
- Benefit: Finnish weather ingestion and heating-context feature preparation for a later matching Finnish pilot.
- Limits: not indoor temperature, occupancy or consumption; not a weather companion for the unrelated BDG/boiler benchmarks.
- Attribution/terms: Finnish Meteorological Institute; review https://en.ilmatieteenlaitos.fi/open-data before commercial use or redistribution. Preserve station identity and request metadata.

## BOPTEST status

Not executed. Prior discovery recorded a TLS certificate failure for the public API; TLS validation was not disabled. A separately validated BOPTEST environment can later support closed-loop simulation. No simulation or MPC result is claimed here.
