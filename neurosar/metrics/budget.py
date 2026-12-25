"""Estimate how much power the ADC can spend on digital calibration."""

from fractions import Fraction
from typing import NamedTuple

from neurosar._numeric import finite_real, positive_integer


class MLPCost(NamedTuple):
    """Parameter and operation counts for a fully connected network.

    Attributes:
        parameters: Total number of weights and biases.
        macs_per_sample: Number of multiply-accumulate operations per sample.
    """

    parameters: int
    macs_per_sample: int


def mlp_cost(shape: tuple[int, int, int]) -> MLPCost:
    """Count parameters and MACs for an MLP with one hidden layer.

    Args:
        shape: Layer sizes as (inputs, hidden units, outputs).

    Returns:
        The parameter count and the MAC count per sample, with one MAC per weight.
    """
    if len(shape) != 3 or not all(map(positive_integer, shape)):
        raise ValueError("Expected three positive integer layer widths")
    inputs, hidden, outputs = map(int, shape)
    macs = inputs * hidden + hidden * outputs
    return MLPCost(macs + hidden + outputs, macs)


class PowerBudget(NamedTuple):
    """Power and energy limits at the break-even point.

    Attributes:
        calibration_uw: Power left for calibration in microwatts, including overhead.
        mac_uw: Power left for MACs in microwatts after subtracting overhead.
        pj_per_mac: Break-even energy in pJ per MAC, or None if mac_uw is zero
            or negative.
    """

    calibration_uw: float
    mac_uw: float
    pj_per_mac: float | None


def calibration_budget(
    *, baseline_uw: float, core_uw: float, ref_uw: float, overhead_uw: float,
    fs_hz: float, macs_per_sample: int,
) -> PowerBudget:
    """Calculate how much power is left for calibration at a given sample rate.

    All power inputs are in microwatts. A negative budget means the design
    already uses more power than the baseline.

    Args:
        baseline_uw: Total power of the uncalibrated ADC that meets the accuracy target.
        core_uw: ADC core power, including SAR control and all bit decisions.
        ref_uw: Reference buffer power.
        overhead_uw: Power for features, storage, and other tasks outside the MACs.
        fs_hz: Sampling rate in Hz.
        macs_per_sample: Number of MACs needed to calibrate one sample.

    Returns:
        The calibration and MAC power budgets and the energy limit per MAC.
    """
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
