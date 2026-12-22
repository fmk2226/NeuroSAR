# Behavioral Model

## Purpose

A Python behavioral model of a 10-bit SAR ADC. It describes the reference droop and recovery caused by CDAC switching, and separates bit-settling error within a conversion from residue left by the previous conversion.

## Contents

| Path | Description |
|---|---|
| `demo.py` | Illustrative model: a 10-bit binary SAR with a simplified reference network, showing how the previous conversion affects the current output code |
| [neurosar/adc](../neurosar/adc/) | Weighted bit trials, chronological decisions and reconstruction |
| [neurosar/reference](../neurosar/reference/) | Nominal switching charge, reference loading and exponential recovery |
| [Reference grid](nonideal/reference_sweep.toml) | Normalized RC parameters and coherent tone settings for the [sweep](../neurosar/sweep.py) |
| [Search](../neurosar/metrics/search.py), [linearity](../neurosar/metrics/linearity.py), [spectrum](../neurosar/metrics/spectrum.py) | Decision faults, transfer edges and coherent FFT metrics |

## Technical Notes

**Illustrative model (`demo.py`)**

- `convert(vin_lsb, droop, pulse, retention)` makes 10 binary decisions on a single-ended, normalized input given in LSB. It returns the output code (0–1023) and the normalized reference deficit at the end of the conversion.
- The state is the normalized reference deficit d. Each bit trial adds a pulse proportional to the trial weight (`pulse`), then scales the deficit by the per-bit retention factor (`retention`). A rejected bit adds one more switching disturbance. A trial bit is kept when `vin ≥ trial × (1 − d)`.
- `probe()` steps the current input from 504 to 512 LSB in 1/8 LSB increments and sets the previous input to 64 or 960 LSB. The previous conversion starts fully recovered. Its final deficit decays to 85% and becomes the starting deficit of the current conversion. The sweep runs once with an ideal source (`pulse = 0`) and once with a simplified RC model (`toy_rc`, `pulse = 0.005`).
- The output file `09_results/demo/history_probe.csv` has the columns `model, previous_lsb, current_lsb, starting_deficit_fraction, ideal_code, raw_code, error_lsb`. Group rows by `current_lsb` to compare the two previous inputs. The ideal source gives identical codes. The simplified model differs at some code boundaries.
- Limitations: the coefficients are illustrative and do not describe any real chip. The model ignores real switch charge, differential arrays, and buffer power. The sweep covers only the region near mid-scale and says nothing about full-scale performance.

## Matched architecture comparison

Run from the repository root. The RC values below are illustrative and have no SKY130 fit.

```shell
python -m neurosar compare
python -m neurosar compare --tau-ns 200 --idle-ns 100 --cdac-over-cdec 0.02
```

Both searches use [the same output width and sample rate](../00_specification/params.toml). Each record keeps all K decisions, including leading zeros. For a fixed sampling and reset interval, each trial gets `(1/fs − idle)/K`. The example gives 90 ns for K = 10 and 75 ns for K = 12. Comparator delay is neglected.

The sweep uses the center of every output bin. A fresh conversion starts fully recovered. Its errors relative to the ideal code isolate settling within the conversion. A second check holds each input fixed after either the lowest or highest code center, starting each preceding conversion with a recovered reference. Count differences between the paired outputs to detect inter-sample residue. Zero differences in this finite sweep do not rule out residual voltage.

For positive integer weights, the code overlap at trial i is `1 + sum(later weights) − weight[i]`. Nonnegative overlaps and a total weight of 1,023 give contiguous nominal coverage. The 12-decision vector is a candidate. With its first weight of 448, the two branches overlap from 448 to 575. If droop causes an early acceptance below 448, subsequent positive weights cannot undo it. Check error direction and magnitude before attributing a benefit to redundancy.

## Reference sweep

From the repository root, choose a new directory on every run.

```shell
python -m neurosar sweep --config 01_behavioral_model/nonideal/reference_sweep.toml --out 09_results/runs/local/grid
```

The [configuration](nonideal/reference_sweep.toml) pairs both searches at each point in the Cartesian product of unloaded time constant and capacitance ratio, plus one ideal control per search. Each pair uses the same period, idle time, current inputs, preceding inputs and coherent tone. The two RC coordinates vary independently. Changing the decoupling capacitance alone at fixed output resistance would also change the unloaded time constant.

### Three starts per input

The center probe uses the same current input after full recovery, after 0.5 LSB and after 1023.5 LSB. Each preceding conversion starts fully recovered. Report the signed fresh error range and compare each history against the fresh output as well as against the other history. Both histories can move the output together. These two inputs probe history dependence without bounding the worst case.

For each fresh conversion, record the first decision that differs from the ideal search. After that point the prefixes can differ, so later word differences do not count as independent faults. The peak threshold drop at each trial uses all actual fresh paths, including paths that have already diverged.

### Single-decision faults

At each code center, invert exactly one ideal decision and repeat the remaining ideal comparisons from the altered prefix. With prefix value p, weight w and remaining sum S, a false rejection can recover an integer target in `[p + w, p + S]` if that prefix is reachable. A false acceptance already exceeds the target. The fault counts enumerate reachable prefixes and trials, with no probability model for physical faults.

### Static and dynamic measurements

The static search starts recovered at each input. Within one decision word the thresholds are fixed by its prefixes. The next input boundary is the smallest rejected threshold, with equality taking the upper branch. Walking these boundaries avoids a finite ramp step. Adjacent words with the same output merge. A skipped code has zero width. For monotone outputs, report peak absolute transition error (INL) and peak absolute width error (DNL) in nominal LSBs, with fixed endpoints 0 and 1024, both end bins included and no gain or offset removal. If the code decreases, report reversals and missing codes and leave both peaks blank.

The coherent sine uses `fin = cycles × fs / n`, a power-of-two record length and a coprime bin below Nyquist. Zero dBFS means a peak of half the input range around midscale. Start recovered at sample `−warmup`, carry the reference state continuously and analyze samples 0 through `n−1` with a rectangular window. The one-sided spectrum doubles interior bin powers and counts Nyquist once. SNDR compares the fundamental to all remaining non-DC power including harmonics. SFDR uses the strongest remaining bin. Report `ENOB = (SNDR − 1.76) / 6.02` without amplitude correction.

See the [archive layout](../09_results/README.md) and [worked experiment](../10_documentation/notes/2026-12-22-m1-rc-01.md).

## Reference model

### Input polarity and threshold

The single-ended model samples `Vcm − Vin` on the top plate with all bottom plates grounded. The top plate then floats. The comparator uses a fixed threshold `Vcm` independent of VREF. The array contains `D = 2^output_bits` units including one grounded dummy. With nominal reference `Vref0` and connected fraction `b = trial / D`, the comparison is

```text
Vin        = vin_lsb × Vref0 / D
Vtop − Vcm = −Vin + b × Vref0 × (1 − d_after)
keep       = (Vtop ≤ Vcm) = (vin_lsb ≥ trial × (1 − d_after))
```

Only the trial voltage follows reference droop. A nonnegative deficit lowers the acceptance threshold in input units. With the configured positive weights and full coverage, the nominal output at a code center can equal or exceed the target. This sign check is specific to this mapping. A threshold or input common mode that tracks VREF requires a new comparison equation.

### Charge and recovery

Normalize charge by `C_total × Vref0`. With accepted fraction a and trial fraction f, the trial draws nominal charge `f(1 − a − f)`. On every rejection, disconnect the trial capacitor from VREF and ground its bottom plate while the retained array is still connected. This draws an additional nominal charge `a f`.

Let r be `C_total / C_dec`, b the fraction connected to the reference after switching and d the fractional deficit. Charge conservation and first-order recovery give

```text
load     = 1 + r b (1 − b)
d_switch = d + (1 − d) r q / load
d_after  = d_switch exp(−Δt / (tau × load))
```

Here q is the normalized charge for that switch and `tau = R_out × C_dec`. Each comparison samples `decision_deficits` after trial settling, before any switch-back.

The final trial follows the same rule as earlier trials. A rejection incurs the `a f` step with zero additional settling time. An acceptance incurs no such step. Only then do all retained capacitors disconnect together, with no further VREF jump. The unloaded network recovers for `idle_s` to give `next_deficit`. The last switch-back affects the next sample and the [digital charge proxy](../04_deep_learning/README.md), while the latched decision stays unchanged.

The model omits switch resistance, sampling feedthrough, comparator errors and differential topology. Match the CDAC sequence and comparison instants against reference waveforms before using fitted parameters. The behavioral charge estimate alone cannot establish power savings.

## Verification

`07_verification/test_demo.py` checks the illustrative model:

- With an ideal source, all 1024 codes convert correctly.
- Range endpoints are correct, and out-of-range inputs raise an error.
- With `retention = 0`, the deficit recovers fully.
- With the ideal source, the output does not depend on the previous input. With the simplified model, it does.

[Search tests](../07_verification/test_sar.py) check both architectures at bin boundaries and centers, reconstruction, overlap direction, charge, timing and history. Spectral and linearity measurements use independent stimuli as described in [verification](../07_verification/README.md).
