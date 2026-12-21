"""Operation counts and break-even power limits for the calibration datapath."""

from decimal import Decimal
from math import isfinite
from typing import NamedTuple


class MLPCost(NamedTuple):
    parameters: int
    macs_per_sample: int


def mlp_cost(shape: tuple[int, int, int]) -> MLPCost:
    """Count weights and biases, with one MAC per dense weight."""
    if len(shape) != 3 or any(type(n) is not int or n < 1 for n in shape):
        raise ValueError("Expected three positive integer layer widths")
    inputs, hidden, outputs = shape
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
    if any(type(p) not in (int, float) or not isfinite(p) or p < 0 for p in powers):
        raise ValueError("Power values must be finite and nonnegative")
    if type(fs_hz) not in (int, float) or not isfinite(fs_hz) or fs_hz <= 0:
        raise ValueError("Sampling rate must be finite and positive")
    if type(macs_per_sample) is not int or macs_per_sample <= 0:
        raise ValueError("MAC count must be a positive integer")

    # An exact decimal tie must not create a tiny positive MAC budget.
    baseline, core, ref, overhead = (Decimal(str(p)) for p in powers)
    calibration_uw = baseline - core - ref
    mac_uw = float(calibration_uw - overhead)
    limit = mac_uw * 1e6 / (fs_hz * macs_per_sample) if mac_uw > 0 else None
    return PowerBudget(float(calibration_uw), mac_uw, limit)
