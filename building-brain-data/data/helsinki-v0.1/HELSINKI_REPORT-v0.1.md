# Helsinki public energy extraction — v0.1

Period: 2023-01–2025-12. 1,810 raw catalog rows collapse to 1,073 unique API property-location names, with 808 distinct linked building codes. These are not confirmed unique physical properties. Meters remain property-level.

Positive heat in 557 property locations; positive electricity in 652.

Fully positive 36-month series: heat 430; electricity 89.

Energy grid: 77,256 rows; quality counts: {'ok': 36730, 'missing': 40112, 'conflicting_source_records': 47, 'zero_review': 331, 'unexpected_unit': 36}. Missing rows are explicit placeholders, not extracted measurements.

Weather: 26,304 hourly temperature rows, 31/36 fully valid months. Station 100971, Helsinki Kaisaniemi. Monthly averages use valid hours only; check coverage before use.

Requests/errors: 274 downloaded or verified cached assets / 0 request or validation errors. See manifest for details.

## Benefits

Local measured heating/electricity baselines, peer-group screening with use/area metadata, weather sensitivity and Qorina ingestion tests. Not client calibration or proof of energy savings.

## Limitations

- Counts refer to API location names, not confirmed unique physical properties. Multiple names can share property codes; entity resolution is required.
- Properties are not individual buildings; never sum these counts with BDG2 as a deduplicated building fleet.
- Monthly meters support baselines and screening, not hourly HVAC control or causal savings validation.
- City weather proxy; no property microclimate or indoor conditions.
- Energy timestamps have no declared timezone; month labels retained without UTC conversion.
- Catalog states EPSG:3857 but response coordinates appear geographic; coordinates not normalized.
- API data may contain gaps and be revised. Zero values require review.
- No holdout split created; split by property and time before ML evaluation.

## Reproduce

Python 3.10+ (standard library). Run `python3 acquire_helsinki.py --output data/helsinki-v0.1`. Requests are sequential, bounded, retried by the shared download helper, and cached with SHA256 receipts. Raw API payloads and individual download receipts are included.

## Attribution / sources

City of Helsinki / Nuuka open API, CC BY 4.0: https://hri.fi/data/api/3/action/package_show?id=helsingin-kaupungin-palvelukiinteistojen-energiankulutustietoja

Finnish Meteorological Institute, CC BY 4.0: https://en.ilmatieteenlaitos.fi/open-data-licence
