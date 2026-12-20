# NeuroSAR

## Analog–Digital Co-Design of a Low-Power SAR ADC with Lightweight Neural-Network Calibration of Reference Errors

At the same sampling rate, input conditions, and effective number of bits (ENOB), can digital calibration recover the accuracy lost by a lower-power reference buffer while using less energy than the buffer saves?

## Quick Start

The demo uses only the Python 3.9+ standard library. Run from the repository root:

```shell
python 01_behavioral_model/demo.py
python -m unittest discover -s 07_verification -v
```

The first command writes `09_results/demo/history_probe.csv` and overwrites it on every run. The second runs the unit tests for the illustrative model. On Windows, `py -3` also works in place of `python`. See [01_behavioral_model](01_behavioral_model/README.md) for the model and its output.

## Technical Approach

| Part | Implementation |
|---|---|
| Behavioral model, data processing, analysis | Python |
| Calibration algorithms | PyTorch floating-point training, quantization-aware training, integer inference |
| Analog front end | SkyWater 130 nm open-source PDK (SKY130). Schematics in Cadence Virtuoso and simulation in Spectre are planned. SAR timing control in Verilog-A |
| Calibration hardware | SystemVerilog datapath, with area, timing, and power from synthesis |

This repository does not include the PDK, EDA software, technology libraries, or OpenAccess design libraries.

## Repository Layout

| Path | Contents |
|---|---|
| [00_specification/](00_specification/) | Milestones M1–M7 and acceptance evidence |
| [01_behavioral_model/](01_behavioral_model/README.md) | Behavioral models of the ideal SAR and the reference network |
| [02_analog_design/](02_analog_design/README.md) | Analog front-end schematics, Verilog-A control, and simulation data export |
| [03_dataset/](03_dataset/README.md) | Sample format, data cleaning, and train/test splits |
| [04_deep_learning/](04_deep_learning/README.md) | Three calibration methods, quantization-aware training, and fixed-point models |
| [05_digital_rtl/](05_digital_rtl/README.md) | SystemVerilog calibration logic, testbenches, synthesis, and power |
| [06_physical_design/](06_physical_design/README.md) | Partial layout, parasitic extraction, and post-layout simulation |
| [07_verification/](07_verification/README.md) | Bit-exact Python and RTL checks, Spectre data replay |
| [08_optimization/](08_optimization/README.md) | Joint sweeps of buffer bias, decoupling capacitance, and digital calibration |
| [09_results/](09_results/README.md) | Experiment results, metrics table, and figures |
| [10_documentation/](10_documentation/) | Research notes, experiment log template, references, thesis, and slides |

## Status

Implemented so far: an illustrative behavioral model with unit tests, and header templates for samples, fixed-point formats, test vectors, and metrics. The other directories define purpose, interfaces, and verification requirements only. There are no transistor-level designs, trained models, RTL, synthesis, or layout results yet, and no conclusion on energy savings.

## Scope

This is a simulation-only study with no tape-out. It covers behavioral models, three calibration methods against an uncalibrated baseline, a transistor-level front-end schematic, quantized training, calibration RTL, synthesis-based power estimates, and ENOB-versus-total-power curves. Partial layout of the CDAC, reference buffer, and decoupling network is optional. Full-chip place-and-route, AMS co-simulation, and tape-out are out of scope.
