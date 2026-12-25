"""Simulate a SAR ADC with binary or redundant bit weights."""

from dataclasses import dataclass

from neurosar.reference import RCReference, switching_charge


@dataclass(frozen=True)
class Conversion:
    """Store the output and reference voltage history of one conversion.

    Attributes:
        raw_bits: One digit per trial in decision order, including leading zeros.
            A '1' means the ADC kept the weight.
        code: Sum of the weights the ADC kept.
        decision_deficits: Fractional drop in VREF at each comparison, before
            any rejected capacitor switches back to ground.
        next_deficit: Fractional drop left after the final switch and idle time.
    """

    raw_bits: str
    code: int
    decision_deficits: tuple[float, ...]
    next_deficit: float


@dataclass(frozen=True)
class SAR:
    """Model a SAR ADC that tries one weight at a time.

    Args:
        output_bits: Number of bits in the output code.
        weights: Positive integer weights in LSBs, in the order the ADC tries
            them. A redundant search uses more trials than output bits.
    """

    output_bits: int
    weights: tuple[int, ...]

    def __post_init__(self):
        """Check that the weights cover every output code without gaps."""
        if type(self.output_bits) is not int or self.output_bits < 1:
            raise ValueError("Expected a positive output width")
        if any(type(w) is not int or w <= 0 for w in self.weights):
            raise ValueError("Expected positive integer weights")
        if sum(self.weights) != self.levels - 1 or min(self.overlap) < 0:
            raise ValueError("Weights must cover the entire output range without gaps")

    @property
    def levels(self) -> int:
        """Number of possible output codes, including zero."""
        return 1 << self.output_bits

    @property
    def overlap(self) -> tuple[int, ...]:
        """Number of ideal codes shared by the two branches of each trial."""
        return tuple(1 + sum(self.weights[i + 1:]) - w for i, w in enumerate(self.weights))

    def convert(self, vin_lsb: float, reference: RCReference | None = None,
                start_deficit: float = 0.0) -> Conversion:
        """Convert one input sample to an unsigned code.

        The top plate starts at Vcm - Vin. The ADC keeps a weight if the
        top plate settles at or below the fixed comparator threshold Vcm.

        Args:
            vin_lsb: Input voltage in nominal LSBs, from 0 to levels inclusive.
            reference: RC model for VREF. Use None for an ideal reference.
            start_deficit: Fraction of nominal VREF missing at the start.
                Use 0 for a fully recovered or ideal reference. For consecutive
                samples, pass next_deficit from the previous conversion.

        Returns:
            A Conversion with the decision bits, output code, and VREF history.
        """
        if not 0 <= vin_lsb <= self.levels or not 0 <= start_deficit < 1:
            raise ValueError("Input or normalized reference deficit outside range")
        if reference is None and start_deficit:
            raise ValueError("An ideal source has no residual deficit")

        dt = reference.bit_time(len(self.weights)) if reference else 0.0
        deficit = start_deficit
        code = 0
        bits, deficits = [], []
        for weight in self.weights:
            trial = code + weight
            if reference:
                up, down = switching_charge(code, weight, self.levels)
                deficit = reference.switch(deficit, up, trial / self.levels, dt)
            deficits.append(deficit)
            keep = vin_lsb >= trial * (1 - deficit)
            bits.append("1" if keep else "0")
            if keep:
                code = trial
            elif reference:
                # Ground every rejected trial, including the last, before releasing the array.
                deficit = reference.switch(deficit, down, code / self.levels, 0.0)
        next_deficit = reference.recover_idle(deficit) if reference else 0.0
        return Conversion("".join(bits), code, tuple(deficits), next_deficit)
