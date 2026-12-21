# Calibration Algorithms and Fixed-Point Implementation

## Purpose

Compare an uncalibrated baseline with three digital calibration methods. Within each SAR architecture, use the same raw decisions, sequence splits and calibration-sample budget. Across architectures, match the input sequences and timing budget while keeping each architecture's full decision stream. The selected model is quantized for integer inference and serves as the reference for the RTL.

## Contents

| Path | Description |
|---|---|
| [neurosar/calibration](../neurosar/calibration/) | Shared feature extraction for training and replay |
| `baselines/` | Nominal-weight reconstruction and bit-weight calibration |
| `models/`, `training/` | Floating-point models and training |
| `qat/` | Quantization-aware training |
| `fixed_point/` | Integer inference reference model. `format.csv` defines the sign, width, fraction bits, scale, zero point, rounding, and overflow handling of each signal |
| `checkpoints/` | Model weights |

## Technical Notes

| Method | Description |
|---|---|
| Uncalibrated | Reconstruction with nominal bit weights, used as the baseline |
| Bit-weight calibration | LMS or least-squares fit of the bit weights and offset |
| Memory polynomial | Fits the residual left after linear calibration, using the weighted code and history terms |
| Lightweight MLP | ReLU network with a scalar residual output. The 4→8→1 reference uses 49 parameters and 40 multiply-accumulates per sample |

The residual is the ideal code minus the reconstructed code. Add the predicted residual to the reconstruction before final rounding and saturation.

## Causal features

For each valid sample, `FeatureExtractor.step(raw_bits, code)` returns four feature sets. Both the memory polynomial and MLP use the same inputs for each comparison. Here `x` is the reconstructed code and `t` counts toggles between the first four decisions of consecutive valid samples (the configured MSB count).

```python
from neurosar.calibration import FeatureExtractor

def feature_rows(params, sar, sequence, *, alpha, beta):
    features = FeatureExtractor(sar.weights, alpha=alpha, beta=beta, msb_count=params.msb_count)
    for raw_bits, reconstructed_code, valid in sequence:
        row = features.step(raw_bits, reconstructed_code, valid=valid)
        if row is not None:
            yield row
```

| Set | Ordered inputs | Comparison |
|---|---|---|
| A | x[n] | Current code only |
| B | x[n], x[n−1], x[n−2] | Two-sample history |
| C | x[n], x[n−1], x[n−2], t[n] | Added toggle count |
| D | x[n], d[n], t[n] | Recursive state in place of the two prior codes |

The state follows `d[n+1] = alpha * d[n] + beta * q[n]`, with `0 <= alpha < 1` and `beta >= 0`. Replaying the K decisions with the nominal weights gives the digital charge proxy `q[n]`. Sum each trial charge and add the rejection charge only for rejected trials, using [switching_charge](../neurosar/reference/) with a unit dummy capacitor. This proxy assumes a fixed reference and ignores recovery within a conversion. It requires no analog probe or true input value.

Include the last rejection charge in `q[n]` because the [reference model](../01_behavioral_model/README.md) returns the rejected capacitor to ground before releasing the array. That contribution enters the state for the next valid sample.

Split sequences before extracting features. Call `reset()` at resets and chip or sequence boundaries. Missing history, initial state and the first toggle count are zero. Invalid cycles produce no features and leave state unchanged. Record a common warm-up interval and exclude it from scoring. Fit normalization and any learned state coefficients on the training split only.

## Model selection and quantization

- The main sweep in [params.toml](../00_specification/params.toml) covers five shapes. Sets B and D use 3→2→1 and 3→4→1. Set C uses 4→4→1, 4→8→1 and 4→16→1.
- For each controlled ablation, hold hidden width H fixed across A, B, C and D. Use the actual feature count as the input width. Include the additional 1→H→1 control for A and recompute parameters and MACs for each shape.
- At M2, compare validation SNDR and ENOB, parameter bits, MACs per sample, feature and history costs, and the [power budget](../08_optimization/README.md). Record the chosen architecture and method, the evidence for potential net savings, and any unresolved power assumptions. A conventional method can win. Defer the decision if evidence is insufficient.
- Freeze the selection before scoring the independent test sequences. Report the baseline and all three methods on the same test set. A budget alone cannot establish net savings.
- Quantization starts from INT8 weights. Each layer records its scale, zero point, accumulator width, right shift, rounding, and saturation. ADC codes and fractional residuals are scaled separately.

## Verification

- [Feature tests](../07_verification/test_calibration.py) check temporal alignment, redundant paths, invalid cycles and reset.
- The integer inference model produces test vectors for bit-exact comparison with the RTL in [07_verification](../07_verification/README.md).
