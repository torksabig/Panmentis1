# Qorina v1 — public-data experiment plan

## Scope

Start heating advisory-first: retrieval explains documented equipment and evidence; a separate time-series model predicts; constrained optimisation is a later simulated experiment. Internet material is evidence with provenance, not trusted executable instructions and not a source of unrestricted control commands.

## Before fitting

1. Verify source and prepared hashes against manifests. Resolve intended reuse rights and attribution. Keep measured and simulated provenance visible in every result.
2. Confirm gas units and timezone interpretation before physical or cross-source analysis. Exclude flagged DST records until adjudicated. Audit numeric ranges, negative readings, constant signals and missingness without silently modifying source values.
3. Use supplied chronological labels: train through 29 September, purge 30 September, validation 1 October–29 November, purge 30 November, test December. The same dates apply to all boiler scenarios. Build windows only within splits; lookback plus horizon must not exceed 24 hours for this purge design. Longer windows need larger purge gaps.
4. Fit scaling, imputation and thresholds on training data only. Keep a separate missingness audit. Default boiler predictors are the 19 dictionary-approved sensors; exclude labels, IDs, metadata, masks and documented leak/conflict columns.

## Experiment A: measured gas forecasting

- Begin with persistence and same-hour-last-week baselines for 1h and 6h forecasts. Score on valid targets in native unresolved units; report MAE, RMSE, valid-target count and coverage per building and split. Do not label metrics kWh.
- Compare a small lag/calendar regression only after data gates pass. Train transformations using training data only. Do not claim an advantage until it beats the baselines on held-out December with comparable coverage.
- Gaps remain gaps: dropping unresolved DST points interrupts regular windows. Require complete, correctly spaced histories or explicitly document a training-only gap treatment.

## Experiment B: simulated boiler diagnostics

- First compare a fault-free-trained anomaly baseline against a small supervised model using the approved sensors. Report false-positive rate on fault-free data, recall per fault family/severity and confusion matrix; do not rely on accuracy dominated by faulty scenarios.
- Avoid random row splits and shared-forcing leakage. Temporal evaluation tests familiar simulated scenarios, not unseen buildings/faults. A later severity- or family-held-out experiment needs separately documented splits, training labels and enough fault-free coverage.
- Check whether predictions exploit missingness, static scenario fingerprints or known measurement biases rather than a transferable diagnostic mechanism. No real-building performance claim follows from this benchmark.

## Evidence preparation for retrieval

- Index source guide passages with URL, page/section, dataset name, measured/simulated flag and licence status. Preserve the original guide as authoritative; extracted text is a convenience and may lose table layout.
- Keep the pressure-setpoint documentation conflict explicit. Do not have an LLM resolve it by guessing or overwrite the original source definition.
- Keep sensor dictionaries and dataset cards separate from operational guidance. No model weights, vector index or company-brain ingestion has been produced in this preparation pass.

## Pilot and control gate

Obtain consenting pilot telemetry: energy units, equipment topology, temperatures, setpoints, occupancy/schedules, control bounds and actuator permissions. Calibrate and run shadow mode before advisory use. Closed-loop MPC needs an independently validated simulator, comfort/safety constraints, fallback and human approval. Real savings require an agreed measurement-and-verification baseline; public datasets alone cannot supply it.
