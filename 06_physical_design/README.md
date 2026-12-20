# Partial Layout

## Purpose

Evaluates how layout parasitics affect reference recovery and calibration. Only the CDAC, the reference buffer, and the decoupling network are laid out. There is no full-chip layout. This part is optional.

## Contents

| Path | Description |
|---|---|
| `cdac/`, `vref_buffer/`, `decoupling/` | Layout design notes for each block |
| `drc_lvs/` | DRC and LVS records |
| `pex/` | Extraction scope and RC conditions |
| `post_layout/` | Schematic versus post-layout simulation |

Layout views are kept in the EDA design library and are not version-controlled. This directory holds only design notes and verification records.

## Technical Notes

- CDAC: unit-capacitor matching, edge environment, routing parasitics, and differential symmetry.
- Reference buffer and decoupling network: power routing, reference-node impedance, and return paths.

## Verification

- DRC and LVS pass under the PDK rules. The extraction scope and RC conditions are recorded.
- The schematic and the PEX netlist are compared under the same stimulus for VREF recovery, SNDR, and power. Results are evaluated first with frozen calibration weights and then after recalibration.
- Reports state which blocks include extracted parasitics and the simulation level of all other blocks.
