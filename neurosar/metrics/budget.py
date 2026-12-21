"""Operation counts and break-even power limits for the calibration datapath."""

from fractions import Fraction
from typing import NamedTuple

from neurosar._numeric import finite_real, positive_integer


class MLPCost(NamedTuple):
    parameters: int
    macs_per_sample: int


def mlp_cost(shape: tuple[int, int, int]) -> MLPCost:
    """Count weights and biases, with one MAC per dense weight."""
    if len(shape) != 3 or not all(map(positive_integer, shape)):
        raise ValueError("Expected three positive integer layer widths")
    inputs, hidden, outputs = map(int, shape)
    macs = inputs * hidden + hidden * outputs
    return MLPCost(macs + hidden + outputs, macs)


class PowerBudget(NamedTuple):
    calibration_uw: float
    mac_uw: float
    pj_per_mac: float | None


def calibration_budget(
    *, baseline_uw: float, core_uw: float, ref_uw: float, overhead_uw: float,
    fs_hz: float, macs_per_sample: int,
) -> PowerBudget:
    """Return signed headroom and the MAC energy limit for one operating point."""
    powers = (baseline_uw, core_uw, ref_uw, overhead_uw)
    if any(not finite_real(p) or p < 0 for p in powers):
        raise ValueError("Power values must be finite and nonnegative")
    if not finite_real(fs_hz) or float(fs_hz) <= 0:
        raise ValueError("Sampling rate must be finite and positive")
    if not positive_integer(macs_per_sample):
        raise ValueError("MAC count must be a positive integer")

    # Parse both decimal and rational spellings exactly at the break-even boundary.
    baseline, core, ref, overhead = (Fraction(str(p)) for p in powers)
    calibration_uw = baseline - core - ref
    mac_uw = float(calibration_uw - overhead)
    limit = mac_uw * 1e6 / (float(fs_hz) * int(macs_per_sample)) if mac_uw > 0 else None
    return PowerBudget(float(calibration_uw), mac_uw, limit)
