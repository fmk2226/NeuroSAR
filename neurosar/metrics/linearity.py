"""Measure static ADC linearity with a fully recovered reference."""

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise

from neurosar.adc import SAR
from neurosar.reference import RCReference


@dataclass(frozen=True)
class Linearity:
    """Static linearity measurements across the full input range.

    If the output code ever decreases as the input rises, both peak errors
    are None and edges_lsb is empty.

    Attributes:
        inl_peak_lsb: Largest absolute error in a code transition, in LSBs.
        dnl_peak_lsb: Largest absolute deviation from the ideal width of one LSB.
        missing_codes: Number of output codes the ADC never produces.
        reversals: Number of transitions to a lower output code.
        edges_lsb: Code boundaries in LSBs, including both ends of the input range.
    """

    inl_peak_lsb: float | None
    dnl_peak_lsb: float | None
    missing_codes: int
    reversals: int
    edges_lsb: tuple[float, ...]


def _intervals(sar: SAR, reference: RCReference | None) -> Iterator[tuple[float, int]]:
    """Find where each decision word first appears as the input rises.

    Args:
        sar: SAR ADC to test.
        reference: RC reference model, or None for an ideal source.

    Yields:
        The lower edge of each range in LSBs and its output code.
    """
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
    """Measure static linearity with the reference fully recovered at each input.

    The calculation uses fixed endpoints and keeps gain and offset errors.
    Each missing code has zero width.

    Args:
        sar: SAR ADC to test.
        reference: RC reference model, or None for an ideal source.

    Returns:
        Peak INL and DNL, missing code and reversal counts, and code boundaries.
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
