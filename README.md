# NeuroSAR

## Analog–Digital Co-Design of a Low-Power SAR ADC with Lightweight Neural-Network Calibration of Reference Errors

At the same sampling rate, input conditions, and effective number of bits (ENOB), can digital calibration recover the accuracy lost by a lower-power reference buffer while using less energy than the buffer saves?

## Quick Start

The shared models and tests use the Python 3.11+ standard library. Run these commands from the repository root.

```shell
python -m neurosar compare
python -m neurosar sweep --out 09_results/runs/local/example
python -m unittest discover -s 07_verification -v
python 01_behavioral_model/demo.py
```

The comparison checks both 10-bit architectures at all 1,024 code centers with an ideal reference. The tests also exercise a finite-impedance reference, digital features and energy budgets. The separate illustrative script overwrites `09_results/demo/history_probe.csv`.

The sweep requires a new output directory. It compares the two searches across a [reference grid](01_behavioral_model/nonideal/reference_sweep.toml) and records settling, history, single-decision recovery, static linearity and coherent sine measurements. See the [experiment record](10_documentation/notes/2026-12-22-m1-rc-01.md) for assumptions and results.

Use [params.toml](00_specification/params.toml) for shared weights, sampling rate, toggle width and network sizes. Supply an experiment copy with `python -m neurosar --params path/to/run.toml compare`. The [model notes](01_behavioral_model/README.md) describe finite-impedance runs. The [power notes](08_optimization/README.md) give a budget example.

## Technical Approach

| Part | Implementation |
|---|---|
| Behavioral model, data processing, analysis | Compare a 10-decision binary SAR and a 12-decision redundant candidate at 1 MS/s with equal time per conversion |
| Calibration algorithms | PyTorch floating-point training, quantization-aware training, integer inference |
| Analog front end | SkyWater 130 nm open-source PDK (SKY130). Schematics in Cadence Virtuoso and simulation in Spectre are planned. SAR timing control in Verilog-A |
| Calibration hardware | SystemVerilog datapath, with area, timing, and power from synthesis |

This repository does not include the PDK, EDA software, technology libraries, or OpenAccess design libraries.

## Repository Layout

| Path | Contents |
|---|---|
| [neurosar/](neurosar/) | Shared SAR search, reference model, calibration features, integer reconstruction and budget functions |
| [00_specification/](00_specification/) | Shared parameters, milestones M1–M7 and acceptance evidence |
| [01_behavioral_model/](01_behavioral_model/README.md) | Behavioral experiments, switching assumptions and illustrative model |
| [02_analog_design/](02_analog_design/README.md) | Analog front-end schematics, Verilog-A control, and simulation data export |
| [03_dataset/](03_dataset/README.md) | Sample format, data cleaning, and train/test splits |
| [04_deep_learning/](04_deep_learning/README.md) | Three calibration methods, quantization-aware training, and fixed-point models |
| [05_digital_rtl/](05_digital_rtl/README.md) | SystemVerilog calibration logic, testbenches, synthesis, and power |
| [06_physical_design/](06_physical_design/README.md) | Partial layout, parasitic extraction, and post-layout simulation |
| [07_verification/](07_verification/README.md) | Bit-exact Python and RTL checks, Spectre data replay |
| [08_optimization/](08_optimization/README.md) | Joint sweeps of buffer bias, decoupling capacitance, and digital calibration |
| [09_results/](09_results/README.md) | Experiment results, metrics table, and figures |
| [10_documentation/](10_documentation/) | Research notes, experiment log template, references, thesis, and slides |

## Model comparison

Use identical stimuli for both architectures. Within each architecture, replay the same complete decision words for nominal reconstruction, calibrated bit weights, a memory polynomial and a residual MLP. Compare direct code history with a recursive estimate of reference droop. Select a method using validation accuracy, implementation cost and potential energy savings, then evaluate it on held-out sequences. A calibration budget is a break-even limit. A net saving requires power evidence and passing accuracy for both designs.

## Scope

This is a simulation-only study with no tape-out. It covers behavioral models, three calibration methods against an uncalibrated baseline, a transistor-level front-end schematic, quantized training, calibration RTL, synthesis-based power estimates, and ENOB-versus-total-power curves. Partial layout of the CDAC, reference buffer, and decoupling network is optional. Full-chip place-and-route, AMS co-simulation, and tape-out are out of scope.
