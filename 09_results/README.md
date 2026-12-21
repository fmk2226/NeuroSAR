# Results

## Purpose

Stores experiment configurations, results, and figures by experiment ID, and collects the metrics of all cases.

## Contents

| Path | Description |
|---|---|
| `demo/` | Output of the illustrative model. CSV files are not version-controlled |
| `runs/` | Formal experiments by ID: configuration, data manifest, logs, weight version, and simulation level |
| `figures/` | Figures |
| `metrics.csv` | Metrics summary header, one row per experiment. Missing values are left blank |

## Technical Notes

`evidence_level` distinguishes behavioral simulation, schematic simulation, partial post-layout simulation, and synthesis estimates. Figures state their evidence level as well, and none are labeled as measured data.

Archive the exact [parameter file](../00_specification/params.toml), timing, source model, split manifest and coefficient versions for each run. Use `K` to distinguish the two searches. Match stimuli across searches and reuse raw decisions within a search.

For M2, `feature_set` identifies the [A–D feature sets](../04_deep_learning/README.md). Record the actual `mlp_shape`, parameter count and MACs per sample. Link each [budget](../08_optimization/README.md) to a passing baseline or label all assumed powers in `notes`. The signed calibration budget includes non-MAC overhead. The MAC energy limit excludes it. Leave the energy limit blank if the remaining budget is nonpositive. Keep budget estimates separate from achieved `P_cal_uW` and `saving_pct`.

Report decoupling area separately from digital area. Identify the capacitor density or extracted layout used for the estimate. Record the M2 selection and supporting run IDs in the [experiment log](../10_documentation/experiment_template.md).
