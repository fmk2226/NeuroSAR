"""Load shared SAR and calibration settings from a TOML file."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path
import tomllib

from neurosar.adc import SAR
from neurosar.metrics.budget import mlp_cost

DEFAULT_PARAMS = Path("00_specification/params.toml")


@dataclass(frozen=True)
class Parameters:
    """Store the settings shared by both SAR searches.

    Attributes:
        fs_hz: Sampling rate in Hz.
        binary: SAR model with one trial per output bit.
        redundant: SAR model with extra trials at the same output width.
        msb_count: Number of leading bits to check for changes between samples.
        shapes: MLP layer sizes in (input, hidden, output) order.
    """

    fs_hz: float
    binary: SAR
    redundant: SAR
    msb_count: int
    shapes: tuple[tuple[int, int, int], ...]


def load_params(path: Path = DEFAULT_PARAMS) -> Parameters:
    """Read and validate the ADC and calibration settings.

    Args:
        path: Path to the TOML file. Defaults to 00_specification/params.toml.

    Returns:
        A Parameters object with both SAR models and the calibration settings.
    """
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    adc, cal = data["adc"], data["calibration"]
    bits, fs = adc["output_bits"], adc["fs_hz"]
    binary = SAR(bits, tuple(adc["binary_weights_lsb"]))
    redundant = SAR(bits, tuple(adc["redundant_weights_lsb"]))
    if len(binary.weights) != bits or len(redundant.weights) <= bits:
        raise ValueError("Expected a binary search and a longer redundant search")
    if type(fs) not in (int, float) or not isfinite(fs) or fs <= 0:
        raise ValueError("Invalid sampling rate")
    count = cal["msb_count"]
    if type(count) is not int or not 1 <= count <= bits:
        raise ValueError("MSB count must fit both decision words")
    shapes = tuple(tuple(shape) for shape in cal["shapes"])
    if not shapes:
        raise ValueError("No MLP sizes configured")
    for shape in shapes:
        mlp_cost(shape)
        if shape[0] not in (1, 3, 4) or shape[2] != 1:
            raise ValueError("Expected a supported feature set and one residual")
    return Parameters(fs, binary, redundant, count, shapes)
