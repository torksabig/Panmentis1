# Qorina public building fleet — v0.3

This extension adds **1,000 distinct measured electricity buildings** from Building Data Genome 2 (BDG2). It is not a collection of 1,000 simulations, client sites, or HVAC systems. The gas and boiler benchmarks delivered in v0.2 remain separate and unchanged.

## What this gives Qorina

- A large, heterogeneous baseline for hourly electricity forecasting and anomaly screening.
- Building metadata for retrieval experiments and grouping by use, site, size and timezone.
- A reproducible ingestion and quality-audit path that can later accept consented client telemetry.
- Separate chronological evaluation windows and a held-out second year for drift testing.

It does **not** establish heating savings, indoor comfort, control safety, or client-specific behaviour. Electricity is a whole-building energy signal, not a substitute for boiler, heat-pump, valve, setpoint, occupancy or room-temperature telemetry.

## Contents and schema

- `bdg2_electricity_1000_buildings.csv.gz`: compressed wide CSV. First column `timestamp`; remaining 1,000 columns are unique source building IDs. Each row is an original source-local hourly timestamp; values are hourly summed electricity consumption in kWh. Empty cells represent missing or rejected readings, never imputed zeros.
- `fleet_building_metadata.csv`: exactly one row per selected building, preserving available source metadata and units (for example `sqm` is square metres). Site names are source identifiers, not client identities. Metadata may be incomplete or unsuitable as predictive features.
- `fleet_quality_summary.csv`: per-building observed/unusable hours, coverage, training eligibility, zero count and range.
- `fleet_time_flags.json`: timezone-specific ambiguous/nonexistent DST timestamps and unknown-zone flags. Join by timestamp and the building's metadata timezone; a flag applies to every building in that timezone. No guessed UTC conversion.
- `fleet_splits.csv`: timestamp-level split labels, joined by timestamp; first-year train/validation/test with 24-hour purge windows, second year `heldout_year`.
- `fleet_manifest-v0.3.json`: source revision, hashes, actual counts, selection policy, site/use breakdowns and detailed quality totals.
- `FLEET_REPORT-v0.3.md`: human-readable results and limitations.
- `acquire_fleet.py` and `prepare_fleet.py`: Python standard-library acquisition/preparation engine; supporting modules and tests are included in the delivery ZIP.

## Reproduce

Requires Python 3.11+ and system IANA timezone data. No cloud keys, paid APIs, pip packages or client credentials are required. Run from the extracted package root:

```sh
python3 acquire_fleet.py --data data
python3 prepare_fleet.py --data data --output data/fleet-v0.3 --buildings 1000
python3 -m unittest discover -s tests -v
```

Acquisition downloads the pinned 175 MB electricity asset if it is not cached, plus metadata and licence. Each byte-level source hash is verified before preparation; changed caches fail rather than silently refresh. Processing is streamed; the compact wide format avoids materialising millions of repeated long-format IDs. The delivery ZIP excludes the large original meter CSV but includes the verified download path, source manifest, metadata, licence and prepared results.

Selection uses only readings before 2016-09-30, requires at least 95% observed training hours and 168 positive training hours, and ranks by training completeness then building ID. It fails if fewer than the requested number qualify. This quality-first sample is **not** a representative random sample of the building population; do not extrapolate fleet performance to all customers.

## Evaluation gates

1. Benchmark seasonal-naive and simple statistical baselines before complex models; fit scalers/imputers only on the training split and never fill held-out targets for scoring.
2. Treat 2017 as a held-out year. Per-building temporal splits measure known-building forecasting, **not** unseen-building transfer. Use separate building/site holdouts for that claim.
3. Review the authors' cleaned-data pipeline: it removes anomalies and electricity zero readings. It may use wider time context; these cleaned files are not a strictly leakage-free raw online benchmark, nor ground-truth fault labels.
4. Do not join unrelated Helsinki weather to these sites. Weather integration needs the source site weather, matching years and time conventions.
5. Keep this historical public corpus separate from consented client data. Public records are retrieval content, never trusted instructions for an agent.

## Attribution and reuse

Miller, C., Kathirgamanathan, A., Picchetti, B., et al. (2020). *The Building Data Genome Project 2, energy meter data from the ASHRAE Great Energy Predictor III competition*. Scientific Data 7, 368. https://doi.org/10.1038/s41597-020-00712-x

Repository: https://github.com/buds-lab/building-data-genome-project-2

Pinned revision: `9b97ccbe90096aff42ed4fd6493bf7ae692d7118`.

Unit/time and cleaning reference: https://pmc.ncbi.nlm.nih.gov/articles/PMC7591488/

The upstream repository licence is Creative Commons Attribution-ShareAlike 4.0; a copy is included. This delivery selects buildings, exports a compressed table, rejects invalid/non-finite/negative values, adds quality/time flags and evaluation splits, and makes no new measurements. Retain attribution and review ShareAlike obligations before redistribution or product integration. This is a research bootstrap, not a completed commercial-rights clearance.
