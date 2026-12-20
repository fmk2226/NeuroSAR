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
