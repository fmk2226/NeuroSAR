# Calibration RTL

## Purpose

A SystemVerilog implementation of the digital calibration datapath, with area, timing, and power from synthesis. The SAR front-end timing is not part of this directory. It comes from the Verilog-A model in [02_analog_design](../02_analog_design/README.md).

## Contents

| Path | Description |
|---|---|
| `src/` | Synthesizable SystemVerilog |
| `tb/` | Testbenches |
| `synthesis/` | Synthesis scripts and timing constraints |
| `activity/` | Switching-activity files from representative inference |
| `reports/` | Technology library, corner, clock, area, timing slack, and static and dynamic power |

## Technical Notes

| Module | Function and checks |
|---|---|
| weight_reconstruct | Decision bit order, writable bit weights, offset, and fraction bits |
| history_buffer, feature_extract | Valid-only updates, reset and short sequences. When using recursive features, use the incoming state before updating it from all K decisions |
| weight_reg, mac_unit | Parameter write and readback, signed multiply-accumulate, and extreme values |
| requantize, correction | Rounding, saturation, and alignment of the residual with the reconstructed code |
| calibration_top | No dropped samples under continuous full-rate input, fixed latency, and aligned valid signals |

- The fixed-point format follows `04_deep_learning/fixed_point/format.csv`. Test vectors come from `07_verification/vectors`.
- All calibrators are synthesized with the same technology and operating conditions. Digital cost includes parameter storage, history buffers, and control.
- If no matching technology library is available, estimates and their uncertainty are reported separately.

## Verification

The RTL and the Python fixed-point model are driven by the same test vectors, and their integer output codes must match exactly. Latency, reset, weight updates, and continuous full-rate input are also checked. See [07_verification](../07_verification/README.md) for the method.
