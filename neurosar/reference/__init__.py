"""Model how CDAC switching changes the reference voltage.

The reference drives the bottom plates of the capacitor array. The comparator
threshold stays fixed even when the reference voltage drops. A deficit of 0.01
means VREF is 1% below its nominal value.
"""

from dataclasses import dataclass
from math import exp, isfinite


def switching_charge(accepted: int, weight: int, levels: int) -> tuple[float, float]:
    """Calculate how much charge one trial draws from the reference.

    Args:
        accepted: Sum of the weights already kept, in LSBs.
        weight: Weight of the capacitor being tried, in LSBs.
        levels: Total number of unit capacitors, including the grounded dummy.

    Returns:
        The trial charge and the extra charge drawn only if the trial is
        rejected. Both are fractions of C_total times nominal VREF.
    """
    if accepted < 0 or weight <= 0 or accepted + weight >= levels:
        raise ValueError("Expected valid CDAC weights including a grounded dummy")
    a, f = accepted / levels, weight / levels
    return f * (1 - a - f), a * f


@dataclass(frozen=True)
class RCReference:
    """Model reference voltage drop and recovery with a first-order RC circuit.

    Args:
        fs_hz: Sampling rate in Hz.
        idle_s: Time in seconds for sampling and reset with the CDAC disconnected.
        tau_s: Time constant in seconds with the CDAC disconnected (R_out * C_dec).
        cdac_over_cdec: Total CDAC capacitance divided by the decoupling capacitance.
    """

    fs_hz: float
    idle_s: float
    tau_s: float  # R_out * C_dec before loading
    cdac_over_cdec: float

    def __post_init__(self):
        """Check the RC values and the timing of each sample."""
        values = (self.fs_hz, self.idle_s, self.tau_s, self.cdac_over_cdec)
        if not all(map(isfinite, values)) or self.fs_hz <= 0 or self.tau_s <= 0:
            raise ValueError("Expected finite parameters and positive fs and tau")
        if self.cdac_over_cdec < 0 or not 0 <= self.idle_s < 1 / self.fs_hz:
            raise ValueError("Invalid capacitance ratio or idle interval")

    def bit_time(self, decisions: int) -> float:
        """Divide the time left after sampling and reset equally among trials.

        Args:
            decisions: Number of trials per conversion.

        Returns:
            Time per trial in seconds.
        """
        return (1 / self.fs_hz - self.idle_s) / decisions

    def switch(self, deficit: float, charge: float, connected: float, duration_s: float) -> float:
        """Update the reference voltage after a switch and a settling interval.

        Args:
            deficit: Fractional drop in VREF just before the switch.
            charge: Normalized charge for this switch from switching_charge.
            connected: Fraction of the CDAC connected to VREF after the switch.
            duration_s: Settling time in seconds. Use 0 for a switch back to ground.

        Returns:
            Fractional drop in VREF at the end of the interval.
        """
        ratio = self.cdac_over_cdec
        load = 1 + ratio * connected * (1 - connected)
        dropped = deficit + (1 - deficit) * ratio * charge / load
        if not 0 <= dropped < 1:
            raise ValueError("Reference collapsed during switching")
        return dropped * exp(-duration_s / (self.tau_s * load))

    def recover_idle(self, deficit: float) -> float:
        """Let VREF recover while the CDAC is disconnected.

        Args:
            deficit: Fractional drop in VREF after the last trial, including
                the switch back to ground if the ADC rejected that weight.

        Returns:
            Fractional drop in VREF at the start of the next conversion.
        """
        return deficit * exp(-self.idle_s / self.tau_s)
