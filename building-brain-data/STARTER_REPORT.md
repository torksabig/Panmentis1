# Building Brain Data — starter extraction report

## Delivered

- A dependency-free Python CLI, usage guide, source registry, and nine passing offline unit tests.
- Complete upstream BDG2 cleaned gas asset (22,002,654 bytes), metadata and licence, pinned to the recorded Git commit and verified against Git-LFS SHA256.
- A normalized selection of 504 meter rows: first three gas meters across the first 168 hourly timestamps. 336 values are present; 168 are missing. No values were filled or invented. There are no duplicate sample keys.
- Helsinki weather observations for January 1, 2024: 72 rows (24 timestamps × temperature, humidity and wind), all numeric and no duplicate sample keys.
- LBNL dataset-page/asset-link discovery. These assets are catalogued, not downloaded or normalized.
- Per-source JSON manifests with exact requests, retrieval times, file hashes, selection bounds and limitations.

## Important boundaries

The BDG and Helsinki examples are separate ingestion demonstrations, not a geographically/time-aligned training dataset. BDG time remains source-local with metadata timezone; DST is unresolved and meter units remain unknown pending upstream verification. One of the selected meter columns is entirely missing in the selected week, so this is an honest parser/quality fixture rather than a ready training set.

BOPTEST catalogue retrieval failed TLS certificate validation in this environment. The error is retained in the discovery manifest; certificate verification was not disabled. No simulator was instantiated or controlled.

Public data can accelerate forecasting, diagnostics and offline experimentation. It cannot establish how a particular client's building behaves or prove savings. Before commercial reuse, review each data licence and retain attribution; the upstream BDG licence is included.

## Recommended next step

Choose one HVAC equipment dataset from the discovered LBNL links, inspect its documentation and licence, then add a schema-specific fault-label adapter and train/validation/test split. Keep simulated, laboratory and real-building examples separate. Use BOPTEST later for offline control-policy experiments once its endpoint validates normally.
