"""Integer reconstruction before final rounding and saturation."""


def reconstruct(raw_bits: str, weights: tuple[int, ...], offset: int = 0) -> int:
    """Sum signed integer weights and offset at their shared binary scale."""
    if not raw_bits or len(raw_bits) != len(weights) or set(raw_bits) - {"0", "1"}:
        raise ValueError("Expected one chronological bit per weight")
    if type(offset) is not int or any(type(w) is not int for w in weights):
        raise ValueError("Weights and offset must be integers")
    return offset + sum(w for bit, w in zip(raw_bits, weights) if bit == "1")
