"""Single-ended CDAC with an inverted top-plate sample and a lumped reference.

The top plate starts at Vcm - Vin. The comparator threshold Vcm is fixed,
independent of the drooping reference that drives the bottom plates.
"""

from dataclasses import dataclass
from math import exp, isfinite


def switching_charge(accepted: int, weight: int, levels: int) -> tuple[float, float]:
    """Return trial and rejection charges in C_total * VREF units, including the last trial."""
    if accepted < 0 or weight <= 0 or accepted + weight >= levels:
        raise ValueError("Expected valid CDAC weights including a grounded dummy")
    a, f = accepted / levels, weight / levels
    return f * (1 - a - f), a * f


@dataclass(frozen=True)
class RCReference:
    """The idle interval includes sampling and reset, with the array disconnected."""

    fs_hz: float
    idle_s: float
    tau_s: float  # R_out * C_dec before loading
    cdac_over_cdec: float

    def __post_init__(self):
        values = (self.fs_hz, self.idle_s, self.tau_s, self.cdac_over_cdec)
        if not all(map(isfinite, values)) or self.fs_hz <= 0 or self.tau_s <= 0:
            raise ValueError("Expected finite parameters and positive fs and tau")
        if self.cdac_over_cdec < 0 or not 0 <= self.idle_s < 1 / self.fs_hz:
            raise ValueError("Invalid capacitance ratio or idle interval")

    def bit_time(self, decisions: int) -> float:
        return (1 / self.fs_hz - self.idle_s) / decisions

    def switch(self, deficit: float, charge: float, connected: float, duration_s: float) -> float:
        """Apply an instantaneous switch, then recover with the new CDAC load."""
        ratio = self.cdac_over_cdec
        load = 1 + ratio * connected * (1 - connected)
        dropped = deficit + (1 - deficit) * ratio * charge / load
        if not 0 <= dropped < 1:
            raise ValueError("Reference collapsed during switching")
        return dropped * exp(-duration_s / (self.tau_s * load))

    def recover_idle(self, deficit: float) -> float:
        return deficit * exp(-self.idle_s / self.tau_s)
