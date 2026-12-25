"""Test how earlier conversions and individual bit errors affect SAR output."""

from dataclasses import dataclass
from typing import NamedTuple

from neurosar.adc import SAR
from neurosar.fixedpoint import reconstruct
from neurosar.reference import RCReference


class Center(NamedTuple):
    """Results for the same input under three starting conditions.

    Attributes:
        target: Ideal code for an input of target + 0.5 LSBs.
        fresh_bits: Decision bits with VREF fully recovered at the start.
        low_bits: Decision bits after a sample at the lowest code center.
        high_bits: Decision bits after a sample at the highest code center.
        fresh: Output code with VREF fully recovered at the start.
        low: Output code after the low input.
        high: Output code after the high input.
    """

    target: int
    fresh_bits: str
    low_bits: str
    high_bits: str
    fresh: int
    low: int
    high: int


@dataclass(frozen=True)
class CenterStats:
    """Summarize output errors and the effect of the previous input.

    A fresh conversion starts with VREF fully recovered. Its signed error
    is the output code minus the ideal code.

    Attributes:
        low_start_deficit: Fractional drop in VREF left by the low input.
        high_start_deficit: Fractional drop in VREF left by the high input.
        fresh_errors: Number of fresh conversions that miss the ideal code.
        min_error_lsb: Smallest signed error for a fresh conversion, in LSBs.
        max_error_lsb: Largest signed error for a fresh conversion, in LSBs.
        low_vs_fresh: Number of centers where low differs from fresh.
        high_vs_fresh: Number of centers where high differs from fresh.
        history_pairs: Number of centers where low and high give different codes.
        max_pair_delta_lsb: Largest absolute difference between low and high in LSBs.
    """

    low_start_deficit: float
    high_start_deficit: float
    fresh_errors: int
    min_error_lsb: int
    max_error_lsb: int
    low_vs_fresh: int
    high_vs_fresh: int
    history_pairs: int
    max_pair_delta_lsb: int


@dataclass
class TrialStats:
    """Track threshold drops and decision errors at one trial.

    Only the first wrong decision in each fresh conversion counts as an error.

    Attributes:
        trial: Trial number, starting at 1.
        weight_lsb: Weight tested at this trial, in LSBs.
        peak_threshold_drop_lsb: Largest drop in the comparison threshold in LSBs,
            including conversions with an earlier error.
        first_false_accept: Number of times the ADC incorrectly kept this weight.
        first_false_reject: Number of times the ADC incorrectly rejected this weight.
    """

    trial: int
    weight_lsb: int
    peak_threshold_drop_lsb: float = 0.0
    first_false_accept: int = 0
    first_false_reject: int = 0


class CenterSweep(NamedTuple):
    """Results of testing every code center.

    Attributes:
        stats: Error counts and comparisons across all inputs.
        trials: Threshold drops and first errors in trial order.
        rows: Decision bits and output codes in order of increasing input.
    """

    stats: CenterStats
    trials: list[TrialStats]
    rows: list[Center]


def probe_centers(sar: SAR, ref: RCReference | None) -> CenterSweep:
    """Check how the previous input affects the output at each code center.

    Test each input with VREF fully recovered, then after a low or high
    sample. Each preceding sample starts with VREF fully recovered.

    Args:
        sar: SAR ADC to test.
        ref: RC reference model, or None for an ideal source.

    Returns:
        Overall statistics, results by trial, and one row per code center.
    """
    starts = [sar.convert(v, ref).next_deficit for v in (0.5, sar.levels - 0.5)]
    trials = [TrialStats(i, w) for i, w in enumerate(sar.weights, 1)]
    rows = []
    for target in range(sar.levels):
        vin = target + 0.5
        fresh = sar.convert(vin, ref)
        low, high = (sar.convert(vin, ref, start) for start in starts)
        for out in (fresh, low, high):
            if reconstruct(out.raw_bits, sar.weights) != out.code:
                raise RuntimeError("Raw decision reconstruction failed")
        rows.append(Center(target, fresh.raw_bits, low.raw_bits, high.raw_bits,
                           fresh.code, low.code, high.code))

        # Only compare decisions while the ideal and actual prefixes still agree.
        prefix = 0
        diverged = False
        for stat, bit, deficit in zip(trials, fresh.raw_bits, fresh.decision_deficits):
            trial = prefix + stat.weight_lsb
            stat.peak_threshold_drop_lsb = max(stat.peak_threshold_drop_lsb, trial * deficit)
            if not diverged and (bit == "1") != (vin >= trial):
                if bit == "1":
                    stat.first_false_accept += 1
                else:
                    stat.first_false_reject += 1
                diverged = True
            if bit == "1":
                prefix = trial

    errors = [row.fresh - row.target for row in rows]
    stats = CenterStats(
        *starts, sum(e != 0 for e in errors), min(errors), max(errors),
        sum(r.low != r.fresh for r in rows), sum(r.high != r.fresh for r in rows),
        sum(r.low != r.high for r in rows), max(abs(r.low - r.high) for r in rows),
    )
    if ref is None and (stats.fresh_errors or stats.low_vs_fresh or stats.high_vs_fresh):
        raise RuntimeError("Ideal-source sweep failed")
    return CenterSweep(stats, trials, rows)


@dataclass
class FaultCounts:
    """Count forced errors and recoveries at one trial across all code centers.

    Attributes:
        trial: Trial number, starting at 1.
        weight_lsb: Weight tested at this trial, in LSBs.
        overlap_lsb: Number of codes reachable whether the weight is kept or rejected.
        false_rejects: Number of times the test forced a correct '1' to '0'.
        recovered_rejects: False rejections that still led to the ideal code.
        false_accepts: Number of times the test forced a correct '0' to '1'.
        recovered_accepts: False acceptances that still led to the ideal code.
    """

    trial: int
    weight_lsb: int
    overlap_lsb: int
    false_rejects: int = 0
    recovered_rejects: int = 0
    false_accepts: int = 0
    recovered_accepts: int = 0


def single_faults(sar: SAR) -> list[FaultCounts]:
    """Test whether later trials can correct one wrong decision.

    At each code center, flip one decision at a time. Repeat the remaining
    comparisons with an ideal reference, starting from the changed code.

    Args:
        sar: SAR ADC to test.

    Returns:
        Error and recovery counts for each trial in decision order.
    """
    counts = [FaultCounts(i, w, overlap)
              for i, (w, overlap) in enumerate(zip(sar.weights, sar.overlap), 1)]
    for target in range(sar.levels):
        vin = target + 0.5
        prefix = 0
        for stat, bit in zip(counts, sar.convert(vin).raw_bits):
            wrong = prefix if bit == "1" else prefix + stat.weight_lsb
            for weight in sar.weights[stat.trial:]:
                if wrong + weight <= vin:
                    wrong += weight
            if bit == "1":
                stat.false_rejects += 1
                stat.recovered_rejects += wrong == target
                prefix += stat.weight_lsb
            else:
                stat.false_accepts += 1
                stat.recovered_accepts += wrong == target
    return counts
