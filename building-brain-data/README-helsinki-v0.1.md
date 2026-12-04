# Helsinki public building-energy material — v0.1

This is a separate, measured public-data cohort for Qorina development, not client-specific telemetry and not an extension of the deduplicated BDG2 1,000-building fleet.

## Contents and interpretation

- `helsinki_property_metadata.csv`: one row per unique API location name, with all catalog name/code variants retained. Names are not confirmed unique physical properties. Conflicting scalar metadata is blanked and flagged.
- `helsinki_building_links.csv`: location-to-building-code links. Energy is measured at the property main meter; these are not individual-building meter readings. A building code may occur under multiple location names.
- `helsinki_monthly_energy.csv`: 2023–2025 monthly heat/electricity grid. Absent readings are blank, not estimated. `ok` means positive, finite, nonnegative kWh; zero values are `zero_review`. Conflicting source records are rejected and preserved in raw payloads.
- `helsinki_quality.csv`: coverage by location and signal; positive, zero, missing and rejected month counts.
- `fmi_hourly_temperature.csv` and `fmi_monthly_temperature.csv`: measured Helsinki Kaisaniemi temperature, station 100971, with hourly quality and monthly coverage. Monthly averages use valid observations only.
- `helsinki_energy_weather.csv`: monthly energy joined to a city weather proxy, not indoor conditions or location-specific microclimate. Energy source month labels have no declared timezone; weather months use Europe/Helsinki, with UTC hour keys to preserve daylight-saving transitions.
- `helsinki_manifest.json`, `helsinki_audit.json`, `HELSINKI_REPORT-v0.1.md` and `raw/`: source URLs, retrieval times, licenses, counts, limitations, SHA256 checksums and retained source payloads/receipts.

## Benefits for Qorina

Use for ingestion tests, seasonal heat/electricity baselines, weather sensitivity and peer-group screening where metadata passes review. Monthly data cannot validate hourly HVAC control, equipment fault labels, client calibration or causal energy savings. Resolve location identities and shared meters before portfolio totals or machine learning. Split by property and time before evaluating models; this release has no predefined holdout split.

## Sources and attribution

City of Helsinki / Nuuka open API, **CC BY 4.0**:

https://hri.fi/data/en_GB/dataset/helsingin-kaupungin-palvelukiinteistojen-energiankulutustietoja

https://helsinki-openapi.nuuka.cloud/swagger

Finnish Meteorological Institute, **CC BY 4.0**:

https://opendata.fmi.fi/wfs

https://en.ilmatieteenlaitos.fi/open-data-licence

License: https://creativecommons.org/licenses/by/4.0/

These are Aether-prepared extracts, deduplications, quality flags and aggregations, not an official endorsed product. Raw observations remain unaltered. Retain the source attribution and identify modifications when redistributing. The API is revised over time; archived receipts document this extraction. Catalog CRS declarations conflict with observed coordinate magnitudes, so coordinates remain raw-only.

## Reproduce

Python 3.10+ and standard library only, with an IANA timezone database available:

```sh
python3 acquire_helsinki.py --output data/helsinki-v0.1 --start-year 2023 --end-year 2025
python3 audit_helsinki.py data/helsinki-v0.1
python3 -m unittest discover -s tests -v
```

Requests are sequential, size-bounded and retried for transient failures; downloaded source assets are cached with verified SHA256 receipts. Each API search is small enough to stay below the published 100,000-row response cap. Run errors are reported in the manifest, not silently converted to measurements. Missing source values are never imputed. Existing cached files represent the archived snapshot; use a new output directory for a fresh acquisition.
