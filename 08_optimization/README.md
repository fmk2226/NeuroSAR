# Energy Comparison at Equal Accuracy

## Purpose

Under a fixed accuracy target, jointly sweeps the reference-buffer bias, decoupling capacitance, calibration method, and quantization width, and compares the total system power of the designs that meet the target.

## Contents

| Path | Description |
|---|---|
| `sweeps/` | Sweep configurations and results, one row per set of conditions |
| `analysis/` | Power and ENOB analysis |

## Technical Notes

**Fixed conditions**: sampling rate, input frequency and amplitude, temperature, process corner, minimum ENOB, and other pass criteria.

**Cases**

| Case | Analog conditions | Digital calibration |
|---|---|---|
| A | Conventional reference buffer that meets the accuracy target at the lowest possible power | None |
| B | Lower bias | None |
| C, D, E | Same as B | Bit-weight calibration, memory polynomial, and lightweight MLP, respectively |

**Power accounting**

- All cases use the same accounting boundary: `P_total = P_core + P_ref + P_cal`. Conventional calibrators are counted as well.
- `P_core` includes basic SAR control and excludes the buffer and the calibrator. If ideal Verilog-A control is used, its power must be estimated or listed as missing. It is never assumed to be zero.
- If digital power is not yet available, the maximum allowed calibration power budget is reported instead.

**Metrics**

- Once a candidate and baseline A both meet the same accuracy target: energy saving = 100 × (1 − P_total / P_A).
- Walden FoM [fJ/step] = P_total [µW] × 1e9 / (fs [Hz] × 2^ENOB).

## Verification

ENOB is plotted against total power, with input conditions fixed within each group. The plot marks the pass line and the lowest-power passing point. If there is no net energy saving, the limiting conditions and reasons are reported.
