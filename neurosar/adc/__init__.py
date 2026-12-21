"""Chronological SAR search for binary and overlapping integer weights."""

from dataclasses import dataclass

from neurosar.reference import RCReference, switching_charge


@dataclass(frozen=True)
class Conversion:
    raw_bits: str
    code: int
    decision_deficits: tuple[float, ...]
    next_deficit: float


@dataclass(frozen=True)
class SAR:
    output_bits: int
    weights: tuple[int, ...]

    def __post_init__(self):
        if type(self.output_bits) is not int or self.output_bits < 1:
            raise ValueError("Expected a positive output width")
        if any(type(w) is not int or w <= 0 for w in self.weights):
            raise ValueError("Expected positive integer weights")
        if sum(self.weights) != self.levels - 1 or min(self.overlap) < 0:
            raise ValueError("Weights must cover the entire output range without gaps")

    @property
    def levels(self) -> int:
        return 1 << self.output_bits

    @property
    def overlap(self) -> tuple[int, ...]:
        """Number of nominal codes common to both branches at each decision."""
        return tuple(1 + sum(self.weights[i + 1:]) - w for i, w in enumerate(self.weights))

    def convert(self, vin_lsb: float, reference: RCReference | None = None,
                start_deficit: float = 0.0) -> Conversion:
        """Keep a trial when the settled top plate is at or below fixed Vcm.

        vin_lsb represents the magnitude of the inverted sample in nominal LSBs.
        decision_deficits precede any rejection. next_deficit includes the final
        switch-back if rejected, array disconnection and unloaded idle recovery.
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
