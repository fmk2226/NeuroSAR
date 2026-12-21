"""Causal features available to the digital calibrator."""

from neurosar._numeric import finite_real, positive_integer
from neurosar.reference import switching_charge


class FeatureExtractor:
    """Produce four feature sets from the same stream of valid conversions."""

    def __init__(
        self, weights: tuple[int, ...], *, alpha: float, beta: float, msb_count: int
    ):
        if len(weights) == 0 or not all(map(positive_integer, weights)):
            raise ValueError("Nominal weights must be positive integers")
        if not positive_integer(msb_count) or msb_count > len(weights):
            raise ValueError("MSB count must be between 1 and K")
        if not finite_real(alpha) or not 0 <= float(alpha) < 1:
            raise ValueError("Expected 0 <= alpha < 1")
        if not finite_real(beta) or beta < 0:
            raise ValueError("Expected a finite, nonnegative beta")
        self.weights = tuple(map(int, weights))
        self.levels = sum(self.weights) + 1  # Unit dummy capacitor
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.msb_count = int(msb_count)
        self.reset()

    def reset(self) -> None:
        """Start a new chip or sequence with no previous decision word."""
        self._last_msbs = None
        self._previous = self._older = self._droop = 0.0

    def _charge(self, raw_bits: str) -> float:
        """Count each trial and every switch-back, including a rejected last bit."""
        accepted = 0
        charge = 0.0
        for bit, weight in zip(raw_bits, self.weights):
            trial, reject = switching_charge(accepted, weight, self.levels)
            charge += trial
            if bit == "1":
                accepted += weight
            else:
                charge += reject
        return charge

    def step(
        self, raw_bits: str, code: float, *, valid: bool = True
    ) -> dict[str, tuple[float, ...]] | None:
        """Use the incoming droop estimate, then update it for the next sample."""
        if not valid:
            return None
        if (not isinstance(raw_bits, str) or len(raw_bits) != len(self.weights)
                or set(raw_bits) - {"0", "1"}):
            raise ValueError("Expected K binary digits in decision order")
        if not finite_real(code):
            raise ValueError("Reconstructed code must be finite")

        msbs = int(raw_bits[:self.msb_count], 2)
        toggles = 0 if self._last_msbs is None else (msbs ^ self._last_msbs).bit_count()
        history = (code, self._previous, self._older)
        features = {
            "A": (code,),
            "B": history,
            "C": (*history, toggles),
            "D": (code, self._droop, toggles),
        }
        self._droop = self.alpha * self._droop + self.beta * self._charge(raw_bits)
        self._older, self._previous = self._previous, code
        self._last_msbs = msbs
        return features
