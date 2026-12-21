# Energy Comparison at Equal Accuracy

## Purpose

Under a fixed accuracy target, jointly sweeps the reference-buffer bias, decoupling capacitance, calibration method, and quantization width, and compares the total system power of the designs that meet the target.

## Contents

| Path | Description |
|---|---|
| [neurosar/metrics/budget.py](../neurosar/metrics/budget.py) | MLP operation counts and calibration power limits |
| `sweeps/` | Sweep configurations and results, one row per set of conditions |
| `analysis/` | Power and ENOB analysis |

## Operating conditions

Fix the sample rate, input frequency and amplitude, temperature, process corner, minimum ENOB and other pass criteria. Use the same total conversion time across architectures. Include the cost of all 10 or 12 decisions in the corresponding core power.

The letters below identify power comparison cases independently of the [feature sets](../04_deep_learning/README.md).

| Case | Analog conditions | Digital calibration |
|---|---|---|
| A | Conventional reference buffer that meets the accuracy target at the lowest possible power | None |
| B | Lower bias | None |
| C, D, E | Same as B | Bit-weight calibration, memory polynomial, and lightweight MLP, respectively |

## Calibration budget at M2

For a passing baseline A, `calibration_budget` computes the break-even limits from the candidate's core and reference power. Use µW for power and Hz for the sampling rate.

```text
calibration_uw = P_A - P_core - P_ref
mac_uw         = calibration_uw - overhead_uw
pj_per_mac     = mac_uw * 1e6 / (fs_hz * macs_per_sample)
```

Run this arithmetic example from the repository root. The input values are illustrative assumptions.

```shell
python -m neurosar budget --baseline-uw 100 --core-uw 60 --ref-uw 30 --overhead-uw 2
```

- `overhead_uw` covers all calibration work outside the counted MACs, including feature extraction, state updates, parameter storage, buffering and control. A zero-overhead scenario gives an optimistic bound and must be labeled as such.
- `mlp_cost(shape)` counts biases in the parameter total and one MAC per dense weight. For a 4→8→1 network at 1 MS/s, an illustrative 10 µW budget with 2 µW overhead leaves 8 µW for 40 MACs per sample. Net savings require less than 0.2 pJ per MAC.
- A nonpositive MAC budget leaves no room for net savings at the specified overhead. The function retains the signed power margins and returns `None` for the energy limit. Label assumed inputs as scenarios and leave unknown power values blank.

## Total power at M7

- Apply `P_total = P_core + P_ref + P_cal` to every case, including conventional calibrators. Count the full cost of digital calibration once.
- `P_core` includes basic SAR control and excludes the buffer and the calibrator. Estimate control power separately when using ideal Verilog-A or list it as missing.
- Calculate `saving_pct = 100 × (1 − P_total / P_A)` only when both designs pass and the power terms are available.
- Walden FoM [fJ/step] = P_total [µW] × 1e9 / (fs [Hz] × 2^ENOB).

## Verification

[Budget tests](../07_verification/test_budget.py) cover network sizes, unit conversion, overhead and exhausted budgets. Plot ENOB against total power with the pass line and the lowest-power passing point marked. If there is no net energy saving, report the limiting conditions and reasons.
