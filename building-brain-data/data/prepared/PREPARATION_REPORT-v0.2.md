# Preparation report v0.2

Prepared at 2026-10-31T22:31:23.867902+00:00

- BDG2: 87,840 hourly gas records, 10 measured buildings, year 2016.
- Gas quality: {'ok': 87752, 'missing': 88}. Units unresolved.
- Time flags: {'local_unconverted': 87820, 'dst_nonexistent': 10, 'dst_ambiguous': 10}.
- Boiler: 148,903 hourly snapshots across 17 simulated scenarios and 22 sensors, year 2018.
- Complete 317,766,502-byte boiler archive downloaded locally; distribution bundle contains prepared snapshots, not the large archive.
- Source CSV members streamed to EOF (ZIP CRC checked), one-minute cadence checked; no archive scripts run.
- Scenario labels follow Table 4 of the source guide. Eight scenarios lack both pump-power signals.
- 19 default boiler features: exclude two label-leaking pump-power columns and ambiguous HWL_DPSPT.
- Gas split counts: {'train': 65520, 'purge': 480, 'validation': 14400, 'test': 7440}.

## Modelling gates

- Sources are separate benchmarks, not a joined client dataset
- Exclude purge and flagged DST records before modelling
- Split before constructing windows; maximum lookback+horizon 24h for this purge
- All boiler scenarios share Chicago TMY forcing; splits are aligned across scenarios
- Chronological splits test known simulated scenarios, not unseen buildings or fault severities
- Sensor units are preserved; no imputation, unit conversion, savings or control claims
- Missingness itself can reveal synthetic scenario identity: audit feature masks; never use missing/invalid flags as fault predictors.
- Licence review remains required for LBNL/FMI commercial reuse. Public availability is not licence clearance.
- BOPTEST live simulation remains unexecuted; prior discovery recorded a TLS certificate failure.
- No model was fitted and no client system was contacted.

See DATASET_CARDS.md and the JSON manifests for provenance, attribution and limitations.

## Independent FMI weather week

504 signal observations; quality counts: {'ok': 502, 'missing': 2}. Kept separate from both benchmarks.
