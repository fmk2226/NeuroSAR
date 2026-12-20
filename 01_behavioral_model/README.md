# Behavioral Model

## Purpose

A Python behavioral model of a 10-bit SAR ADC. It describes the reference droop and recovery caused by CDAC switching, and separates bit-settling error within a conversion from residue left by the previous conversion.

## Contents

| Path | Description |
|---|---|
| `demo.py` | Illustrative model: a 10-bit binary SAR with a simplified reference network, showing how the previous conversion affects the current output code |
| `nonideal/` | Non-ideal models that compute charge and reference recovery for a given CDAC switching scheme |
| `metrics/` | Coherent-sampling FFT, spectral and linearity metrics |

## Technical Notes

**Illustrative model (`demo.py`)**

- `convert(vin_lsb, droop, pulse, retention)` makes 10 binary decisions on a single-ended, normalized input given in LSB. It returns the output code (0–1023) and the normalized reference deficit at the end of the conversion.
- The state is the normalized reference deficit d. Each bit trial adds a pulse proportional to the trial weight (`pulse`), then scales the deficit by the per-bit retention factor (`retention`). A rejected bit adds one more switching disturbance. A trial bit is kept when `vin ≥ trial × (1 − d)`.
- `probe()` steps the current input from 504 to 512 LSB in 1/8 LSB increments and sets the previous input to 64 or 960 LSB. The previous conversion starts fully recovered. Its final deficit decays to 85% and becomes the starting deficit of the current conversion. The sweep runs once with an ideal source (`pulse = 0`) and once with a simplified RC model (`toy_rc`, `pulse = 0.005`).
- The output file `09_results/demo/history_probe.csv` has the columns `model, previous_lsb, current_lsb, starting_deficit_fraction, ideal_code, raw_code, error_lsb`. Group rows by `current_lsb` to compare the two previous inputs. The ideal source gives identical codes. The simplified model differs at some code boundaries.
- Limitations: the coefficients are illustrative and do not describe any real chip. The model ignores real switch charge, differential arrays, and buffer power. The sweep covers only the region near mid-scale and says nothing about full-scale performance.

**Full model**

- `nonideal` computes the charge drawn from the reference at each bit under the actual CDAC switching scheme, together with the reference recovery. Reference-network parameters are fitted to Spectre waveforms.
- `metrics` computes spectral metrics with a coherent-sampling FFT.
- An ideal-source case is always kept for comparison. With the current input fixed and the previous input varied, ideal and finite-impedance sources are compared to separate bit-settling error from inter-sample residue.

## Verification

`07_verification/test_demo.py` checks the illustrative model:

- With an ideal source, all 1024 codes convert correctly.
- Range endpoints are correct, and out-of-range inputs raise an error.
- With `retention = 0`, the deficit recovers fully.
- With the ideal source, the output does not depend on the previous input. With the simplified model, it does.

The full model is checked code by code with an ideal source for range endpoints, decision order, and reconstruction.
