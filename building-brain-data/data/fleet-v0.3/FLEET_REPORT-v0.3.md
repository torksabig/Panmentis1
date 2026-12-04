# Qorina public building fleet — v0.3

- Distinct measured electricity buildings: **1,000**
- Source period: 2016-01-01T00:00:00 to 2018-01-01T00:00:00 (exclusive)
- Hourly timestamps per building: 17,544
- Building-hour slots: 17,544,000
- Valid observed readings: **17,066,854** (97.28% coverage)
- Empty/rejected slots: 477,146; no imputation
- Sites represented: 16
- Training-quality eligible source buildings: 1,154

## Sites

- Bear: 75 buildings
- Bobcat: 19 buildings
- Bull: 17 buildings
- Crow: 4 buildings
- Eagle: 69 buildings
- Fox: 126 buildings
- Gator: 18 buildings
- Hog: 134 buildings
- Lamb: 120 buildings
- Moose: 10 buildings
- Mouse: 5 buildings
- Peacock: 35 buildings
- Rat: 274 buildings
- Robin: 52 buildings
- Shrew: 9 buildings
- Wolf: 33 buildings

## Evaluation windows

- train: 6,552 timestamps
- purge: 48 timestamps
- validation: 1,440 timestamps
- test: 744 timestamps
- heldout_year: 8,760 timestamps

## Uses and boundaries

Use for electricity forecasting baselines, cross-building experiments, metadata retrieval and data-quality tooling.
This is historical, public, source-cleaned electricity data — not 1,000 heating systems, client telemetry, fault ground truth or evidence of control savings.
Selection is quality-first, not a representative random sample. Cleaned upstream data can use wider time context; use raw data before claiming leakage-free online evaluation.
Timestamps retain source-local conventions. DST flags are provided; no UTC conversion or unrelated weather join is performed.

## Provenance and reuse

- Paper: https://doi.org/10.1038/s41597-020-00712-x
- Pinned upstream revision: `9b97ccbe90096aff42ed4fd6493bf7ae692d7118`
- Source: https://github.com/buds-lab/building-data-genome-project-2
- Upstream licence: CC BY-SA 4.0; retain attribution and review ShareAlike obligations before redistribution/product integration.
- Modifications: selected columns, compressed export, invalid-value rejection, quality reports and evaluation splits.
- Source and output hashes are recorded in `fleet_manifest-v0.3.json`.
