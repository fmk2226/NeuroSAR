# Analog Front-End Design

## Purpose

Design of the SAR ADC analog front end, with a focus on the reference network. Reference-only tests replay a fixed switching sequence to compare VREF at each comparison instant. Closed-loop tests export per-bit decisions and reference waveforms for the dataset and calibration. The process is the SkyWater 130 nm open-source PDK (SKY130).

## Contents

| Path | Description |
|---|---|
| `cell_plan.csv` | Cell list: library, cell, views, checks, and status. `layout*` marks optional partial layout |
| `veriloga/` | Verilog-A model of the SAR timing control |
| `testbenches/` | Test circuits and simulation conditions |
| `exports/` | Exported per-bit decisions and reference waveforms, in the format defined in [03_dataset](../03_dataset/README.md). Data files are not version-controlled |

## Technical Notes

- Cells: sampling switch, unit capacitor and CDAC, StrongARM comparator, reference buffer, and decoupling network. SAR control is written in Verilog-A, and the top level closes the conversion loop.
- Compare an ideal source, a finite output impedance with decoupling capacitance and a transistor-level reference buffer with adjustable bias.
- Across architectures, match the input, total sampling period and sampling/reset interval. Record the K-specific switch timing, comparator delay, array size and control power. The [behavioral weights](../00_specification/params.toml) specify a candidate search and require an independent circuit feasibility check.
- Each simulation records the PDK version, device models, process corner, supply, input common mode, capacitor type, and transient settings.
- All decisions are latched on the end-of-conversion event, and reference labels are aligned to the sampling instants. Per-bit reference waveforms and the decisions of every conversion are kept, not just the final code.
- The repository holds only the cell list, Verilog-A sources, test conditions, and the export interface. It does not contain the PDK, technology libraries, or OpenAccess design libraries.

## Verification

- `tb_reference` drives the reference network with a repeatable switching sequence. It checks stability, output swing, VREF error at the comparison instant, and cycle-averaged supply power. The test is repeated after the comparator and sampling switch are added.
- `tb_sar` verifies full conversion and data export. Fix the input waveform and timing for each source. Allow each decision to determine the next switch in its own closed loop.
- Stimuli: ramp, coherent sine, alternating high and low codes, and identical current inputs preceded by different inputs. The last case is also rerun with an ideal reference to rule out other memory effects, such as those from the sampler.
