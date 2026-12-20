# Calibration Algorithms and Fixed-Point Implementation

## Purpose

Compares an uncalibrated baseline with three digital calibration methods, using the same raw decisions, data splits, and calibration-sample budget. The selected model is quantized for integer inference and serves as the reference for the RTL.

## Contents

| Path | Description |
|---|---|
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
| Lightweight MLP | 4→8→1 ReLU network (49 parameters, 40 multiply-accumulates per sample). Inputs are the current reconstructed code, the two previous reconstructed codes, and the MSB toggle count. The output is the predicted residual |

- The memory polynomial and the MLP share the same main features. Ablation runs remove the history terms and the toggle count separately.
- The MSB toggle count is the number of ones in the XOR of the first four raw decisions of the current and previous conversions. It is a digital proxy and does not equal the actual CDAC switching charge.
- The residual is defined as target minus reconstruction, so the final code is the reconstructed code plus the predicted residual. Normalization parameters are computed on the training set only.
- Quantization starts from INT8 weights. Each layer records its scale, zero point, accumulator width, right shift, rounding, and saturation. ADC codes and fractional residuals are scaled separately.

## Verification

- Each model reports SNDR, parameter bits, compute cost, and the required history length.
- The integer inference model produces test vectors for bit-exact comparison with the RTL in [07_verification](../07_verification/README.md).
