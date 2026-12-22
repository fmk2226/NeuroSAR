# Layered Verification

## Purpose

Checks that the behavioral model, the Python fixed-point model, and the calibration RTL agree, and evaluates spectrum and power on independent test sequences.

## Contents

| Path | Description |
|---|---|
| `test_demo.py` | Unit tests for the illustrative model. See [01_behavioral_model](../01_behavioral_model/README.md) for coverage |
| `test_sar.py` | Both searches, reconstruction, loading, matched timing, fixed-threshold error direction and the effect of the last switch-back on history and digital features |
| `test_search.py` | Single-decision recovery, first divergence and two preceding inputs that shift the current output together |
| `test_linearity.py` | Transfer edges, multiple words per code, missing codes and downward transitions |
| `test_spectrum.py` | Warm-up phase, coherent bins, harmonic folding, Nyquist power and ideal quantization |
| `test_sweep.py` | Matched timing, continuous state replay, archived inputs, invalid configurations and overwrite protection |
| `test_calibration.py` | Decision-only features, recursive state, valid cycles and reset |
| `test_budget.py` | Network costs, power limits, unit conversion and infeasible cases |
| `vectors/` | Test vectors. `vector_schema.csv` is the header |
| `replay/` | Replay of Spectre decision data |
| `logs/` | Verification logs |

Run from the repository root:

```shell
python -m unittest discover -s 07_verification -v
```

## Verification Levels

1. **SAR search**. Check endpoints, decision order and reconstruction for K = 10 and K = 12. Repeat the same input sequences with a finite-impedance reference and a matched conversion period. Compare fresh and history-dependent errors separately.
2. **Decision replay**: Spectre decisions are replayed in time order into the Python fixed-point model. Inputs and expected outputs are saved to `vectors`. One-way post-processing can be replayed offline.
3. **RTL comparison**: the same vectors drive the RTL. Outputs are matched by valid-output index and checked for dropped or repeated samples, reset, and weight updates. Integer codes must match exactly. At the first mismatch, the input, weight version, and intermediate values are logged.
4. **Spectrum and power**: evaluated on independent test sequences. The coherent sine uses fin = k × fs / N, with k and N coprime, and the start-up segment is discarded. The SNDR denominator keeps the harmonics and excludes DC and the fundamental. ENOB is derived from a near-full-scale input with a single amplitude convention.
