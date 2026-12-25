"""Generate a coherent sine wave and measure the ADC output spectrum."""

from cmath import rect
from collections.abc import Iterable
from dataclasses import dataclass
from math import fsum, gcd, inf, log10, sin, tau
from numbers import Integral

from neurosar._numeric import finite_real, positive_integer


@dataclass(frozen=True)
class Spectrum:
    """Frequency-domain measurements for one sine wave.

    Attributes:
        sndr_db: Ratio of signal power to noise and distortion power, in dB.
        sfdr_db: Ratio of signal power to the strongest spur's power, in dB.
        enob_bit: Effective number of bits from SNDR, without amplitude correction.
    """

    sndr_db: float
    sfdr_db: float
    enob_bit: float


def _check_tone(n: int, cycles: int) -> tuple[int, int]:
    """Check the FFT length and tone bin and return both as integers."""
    if not positive_integer(n) or not positive_integer(cycles):
        raise ValueError("FFT length and cycle count must be positive integers")
    n, cycles = int(n), int(cycles)
    if n & (n - 1):
        raise ValueError("FFT length must be a power of two")
    if 2 * cycles >= n or gcd(n, cycles) != 1:
        raise ValueError("Expected a bin below Nyquist and coprime to the FFT length")
    return n, cycles


def coherent_sine(levels: int, n: int, cycles: int, amplitude_dbfs: float,
                  warmup: int) -> tuple[float, ...]:
    """Generate a sine wave centered at the midpoint of the ADC input range.

    Args:
        levels: Number of ADC output codes.
        n: Number of samples for the FFT. Must be a power of two.
        cycles: Whole cycles in the FFT record. Must be positive, less than n / 2,
            and coprime to n.
        amplitude_dbfs: Peak amplitude in dBFS. The maximum is 0 dBFS,
            which gives a peak of half the input range.
        warmup: Number of extra samples before the FFT record.

    Returns:
        Input values in LSBs, including warm-up samples. The first sample after
        warm-up has zero phase.
    """
    n, cycles = _check_tone(n, cycles)
    if not positive_integer(levels):
        raise ValueError("Expected a positive integer number of levels")
    if not isinstance(warmup, Integral) or isinstance(warmup, bool) or warmup < 0:
        raise ValueError("Warm-up length must be a nonnegative integer")
    if not finite_real(amplitude_dbfs) or amplitude_dbfs > 0:
        raise ValueError("Expected a finite amplitude at or below 0 dBFS")
    center = int(levels) / 2
    peak = center * 10 ** (float(amplitude_dbfs) / 20)
    return tuple(center + peak * sin(tau * ((i * cycles) % n) / n)
                 for i in range(-int(warmup), n))


def _fft(values: list[complex]) -> list[complex]:
    """Compute the radix-2 FFT and store the result in the input list."""
    n = len(values)
    if n == 1:
        return values
    even = _fft(values[::2])
    odd = _fft(values[1::2])
    for k in range(n // 2):
        term = rect(1, -tau * k / n) * odd[k]
        values[k] = even[k] + term
        values[k + n // 2] = even[k] - term
    return values


def spectrum(codes: Iterable[float], cycles: int) -> Spectrum:
    """Measure SNDR, SFDR, and ENOB from one coherent sine wave.

    The FFT uses a rectangular window. SNDR counts all power outside DC and
    the fundamental as noise and distortion, including harmonics.

    Args:
        codes: ADC output samples after warm-up. The count must be a power of two.
        cycles: FFT bin of the fundamental. It must be positive, below Nyquist,
            and coprime to the sample count.

    Returns:
        SNDR and SFDR in dB and the effective number of bits.
    """
    samples = list(codes)
    n, cycles = _check_tone(len(samples), cycles)
    if not all(map(finite_real, samples)):
        raise ValueError("Expected finite real samples")
    bins = _fft([complex(x) for x in samples])
    # Drop DC and fold negative frequencies. Nyquist has no distinct mirror.
    powers = [2 * abs(x) ** 2 for x in bins[1:n // 2]]
    powers.append(abs(bins[n // 2]) ** 2)
    signal = powers.pop(cycles - 1)
    if signal == 0:
        raise ValueError("No signal power at the specified fundamental")
    spur = max(powers)
    sndr = 10 * log10(signal / fsum(powers)) if spur else inf
    sfdr = 10 * log10(signal / spur) if spur else inf
    return Spectrum(sndr, sfdr, (sndr - 1.76) / 6.02)
