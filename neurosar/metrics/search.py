"""Code-center probes and single-decision faults in a weighted SAR search."""

from dataclasses import dataclass
from typing import NamedTuple

from neurosar.adc import SAR
from neurosar.fixedpoint import reconstruct
from neurosar.reference import RCReference


class Center(NamedTuple):
    target: int
    fresh_bits: str
    low_bits: str
    high_bits: str
    fresh: int
    low: int
    high: int


@dataclass(frozen=True)
class CenterStats:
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
    trial: int
    weight_lsb: int
    peak_threshold_drop_lsb: float = 0.0
    first_false_accept: int = 0
    first_false_reject: int = 0


class CenterSweep(NamedTuple):
    stats: CenterStats
    trials: list[TrialStats]
    rows: list[Center]


def probe_centers(sar: SAR, ref: RCReference | None) -> CenterSweep:
    """Hold the input fixed and compare recovered, low and high histories."""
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
    trial: int
    weight_lsb: int
    overlap_lsb: int
    false_rejects: int = 0
    recovered_rejects: int = 0
    false_accepts: int = 0
    recovered_accepts: int = 0


def single_faults(sar: SAR) -> list[FaultCounts]:
    """Invert one ideal decision, then re-evaluate the suffix on the new branch."""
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
