"""Static code transitions for the single-ended SAR with a recovered reference."""

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise

from neurosar.adc import SAR
from neurosar.reference import RCReference


@dataclass(frozen=True)
class Linearity:
    inl_peak_lsb: float | None
    dnl_peak_lsb: float | None
    missing_codes: int
    reversals: int
    edges_lsb: tuple[float, ...]


def _intervals(sar: SAR, reference: RCReference | None) -> Iterator[tuple[float, int]]:
    """Walk reachable decision words in input order, yielding left edge and code."""
    left = 0.0
    while left < sar.levels:
        out = sar.convert(left, reference)
        # Each threshold depends only on the preceding bits. As input rises,
        # the first changed decision must cross a previously rejected threshold.
        right = float(sar.levels)
        accepted = 0
        for weight, bit, deficit in zip(sar.weights, out.raw_bits, out.decision_deficits):
            if bit == "1":
                accepted += weight
            else:
                right = min(right, (accepted + weight) * (1 - deficit))
        if right <= left:
            raise RuntimeError("Rejected threshold did not exceed the input")
        yield left, out.code
        left = right  # Equality accepts the trial, entering the next interval.


def linearity(sar: SAR, reference: RCReference | None = None) -> Linearity:
    """Use nominal LSBs, fixed endpoints and no gain or offset removal.

    Edges include both endpoints. Skipped codes have zero width. A downward
    transition invalidates the ordered edge list and both peak metrics.
    """
    edges = [0.0]
    seen = set()
    previous = reversals = 0
    for left, code in _intervals(sar, reference):
        seen.add(code)
        if code < previous:
            reversals += 1
        if not reversals:
            # Repeated codes merge adjacent words. Jumps repeat the edge.
            edges.extend([left] * (code - previous))
        previous = code

    missing = sar.levels - len(seen)
    if reversals:
        return Linearity(None, None, missing, reversals, ())
    edges.append(float(sar.levels))
    inl = max(abs(edge - i) for i, edge in enumerate(edges[1:-1], 1))
    dnl = max(abs(hi - lo - 1) for lo, hi in pairwise(edges))
    return Linearity(inl, dnl, missing, 0, tuple(edges))
