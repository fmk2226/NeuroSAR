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

## Matched reference experiments

`python -m neurosar sweep --out <new-directory>` writes a self-contained set of inputs and tables. The [example archive](runs/m1-rc-01/) uses one study ID. The source label and K complete the case ID. RC labels follow the configured order, with the capacitance ratio varying fastest. Use a new study ID for changed conditions.

| File | Contents |
|---|---|
| `params.toml`, `sweep.toml`, `manifest.json` | Exact input copies, Python version and SHA-256 digests of the inputs and package sources with CRLF normalized to LF |
| `sweep.csv` | Timing, RC values, normalized preceding deficits, code-center errors, history comparisons, missing codes and downward transitions |
| `trials.csv` | Comparison time from the first trial switch, peak threshold drop and counts of first incorrect decisions on recovered inputs |
| `faults.csv` | Single forced decision errors and recoveries by K and one-based trial, independent of RC values |
| `metrics.csv` | One case per row using the [shared header](metrics.csv). Dynamic metrics use continuous inputs, static metrics use recovered starts. Power and physical quantities remain blank |
| `local/*-centers.csv` | One row per target at `vin_lsb = target + 0.5`. The three words and codes correspond to recovered, low and high starts |
| `local/*-sine.csv` | Continuous sequence with normalized starting deficit and chronological decision word. Negative sample indices mark the discarded warm-up |

Read bit strings as text, including leading zeros. The raw `local/` files are generated on every run and excluded from version control. The [experiment record](../10_documentation/notes/2026-12-22-m1-rc-01.md) gives the replay command.
