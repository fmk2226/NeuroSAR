"""Validation for scalar inputs, including numeric types from array libraries."""

from math import isfinite
from numbers import Integral, Real


def positive_integer(value: object) -> bool:
    """Check whether value is an integer greater than zero, excluding booleans."""
    return isinstance(value, Integral) and not isinstance(value, bool) and int(value) > 0


def finite_real(value: object) -> bool:
    """Check whether value is a real number that fits in a finite float.

    Booleans are excluded even though Python treats them as integers.
    """
    if not isinstance(value, Real) or isinstance(value, bool):
        return False
    try:
        return isfinite(value)
    except OverflowError:
        return False
