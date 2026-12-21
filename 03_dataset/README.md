# Dataset

## Purpose

Collects per-conversion data from the behavioral model and from Spectre simulations, for training and testing the calibration algorithms.

## Contents

| Path | Description |
|---|---|
| `sample_schema.csv` | Sample header, one row per conversion |
| `raw/` | Raw exported files, not version-controlled |
| `processed/` | Cleaned and time-aligned data |
| `splits/` | Assignment of each sequence to the training, validation, or test set |

## Technical Notes

- Read `raw_bits_msb_first` as text and keep leading zeros. The first bit is the earliest decision. Require exactly `K` digits, one per archived weight. The M1 comparison uses 10 and 12 decisions. Reconstruct `raw_code` with the archived weights. Parsing the redundant word as an unsigned integer gives the wrong code.
- Per-bit VREF waveforms are stored separately and linked by `run_id`, `sequence_id`, and `n`.
- Labels are computed after inputs and outputs are aligned in time. `ideal_code` is generated from the known reference signal.
- Each batch records the simulation level, PDK, temperature, supply, mismatch seed, control mode, and weight version.
- Outputs of the illustrative model are never treated as measured or chip-level data.

## Preventing Data Leakage

- Inference uses only what is available in practice: decisions, decision history, and known configuration. `ideal_code`, the true input, and `vref_probe_V` are used only for labels or analysis.
- Split by sequence before building history windows or recursive features. Reset both at each chip and sequence boundary. Use matched sequence assignments for both search lengths. Hold out independent frequencies, amplitudes and random seeds for testing.
- Per-chip calibration uses separate calibration and test sequences from the same chip. Studies of cross-chip generalization hold out whole chips.
