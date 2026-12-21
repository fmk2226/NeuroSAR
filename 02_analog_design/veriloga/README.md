# SAR Control Model (Verilog-A)

## Purpose

`sar_logic.va` generates the SAR conversion timing. It replaces the digital control logic in transistor-level front-end simulations.

## Technical Notes

After sampling ends, the model issues trial controls one bit at a time according to the CDAC switching scheme. For each bit it waits for settling, compares, and stores the result before moving on. At the end of the conversion it latches all K decisions and asserts a valid pulse.

For [single-ended behavioral replay](../../01_behavioral_model/README.md), sample `Vcm − Vin` on the top plate and retain a trial when the settled top plate is at or below fixed Vcm. This threshold is independent of VREF.

After each rejected decision, disconnect the trial bottom plate from VREF and ground it while retained capacitors remain connected. Apply this ordering even on trial K. A final acceptance skips the switch-back. Then disconnect all retained capacitors together and start idle recovery. The behavioral comparison allocates no extra settling interval to a switch-back. Record any physical switch delays when matching circuit waveforms.

## Verification

Check all code ranges with an ideal comparator and an ideal reference. Then repeat with transistor-level blocks. For final acceptance and rejection, compare VREF at the last decision, after the switches open and at the start of the next conversion.
