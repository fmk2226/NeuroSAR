"""Build calibration features from SAR decisions and reconstructed codes."""

from neurosar._numeric import finite_real, positive_integer
from neurosar.reference import switching_charge


class FeatureExtractor:
    """Track recent codes and estimate reference droop for one sample sequence.

    Args:
        weights: Nominal bit weights in decision order, in LSBs.
        alpha: Fraction of the previous droop estimate to keep (0 <= alpha < 1).
        beta: Nonnegative scale factor for the charge drawn by each conversion.
        msb_count: Number of leading decisions to compare between valid samples.

    Attributes:
        levels: Sum of the weights plus one for the grounded dummy capacitor.
        _last_msbs: Leading bits of the last valid sample, or None after reset.
        _previous: Most recent valid code.
        _older: Valid code just before _previous.
        _droop: Estimated reference drop at the start of the next valid sample.
    """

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
        """Clear the history and droop estimate before a new chip or sequence."""
        self._last_msbs = None
        self._previous = self._older = self._droop = 0.0

    def _charge(self, raw_bits: str) -> float:
        """Estimate the charge drawn by one conversion from its decision bits.

        Args:
            raw_bits: One binary digit per trial, in decision order.

        Returns:
            Total normalized charge for all trials, including the extra charge
            each time a rejected capacitor switches back to ground.
        """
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
        """Build four feature sets, then update the history for the next sample.

        The toggle count tracks how many leading bits changed since the last
        valid sample. Missing codes and the first toggle count start at zero.

        A = (current code,)
        B = (current code, previous code, code two samples ago)
        C = (current code, previous code, code two samples ago, toggle count)
        D = (current code, droop estimate before this sample, toggle count)

        Args:
            raw_bits: One binary digit per trial, including leading zeros.
            code: Reconstructed code for this sample. It can be fractional.
            valid: If False, skip this sample and leave the history unchanged.

        Returns:
            A dictionary mapping A through D to feature tuples, or None if skipped.
        """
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
