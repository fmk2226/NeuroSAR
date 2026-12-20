# SAR Control Model (Verilog-A)

## Purpose

`sar_logic.va` generates the SAR conversion timing. It replaces the digital control logic in transistor-level front-end simulations.

## Technical Notes

After sampling ends, the model issues trial controls one bit at a time according to the CDAC switching scheme. For each bit it waits for settling, compares, and stores the result before moving on. At the end of the conversion it latches all K decisions and asserts a valid pulse.

## Verification

All code ranges are first checked with an ideal comparator and an ideal reference. The transistor-level blocks are then swapped in.
