"""Compare two SAR searches at the same sample rate and idle time."""

import csv
from dataclasses import asdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from platform import python_version
import re
from tempfile import TemporaryDirectory
import tomllib

from neurosar._numeric import finite_real
from neurosar.adc import SAR
from neurosar.config import load_params
from neurosar.metrics.linearity import linearity
from neurosar.metrics.search import Center, probe_centers, single_faults
from neurosar.metrics.spectrum import Spectrum, coherent_sine, spectrum
from neurosar.reference import RCReference

DEFAULT_SWEEP = Path("01_behavioral_model/nonideal/reference_sweep.toml")
METRICS_HEADER = Path("09_results/metrics.csv")


def _references(fs_hz, idle_ns, tau_ns, cdac_over_cdec):
    """Generate an ideal reference followed by all combinations of RC settings.

    Args:
        fs_hz: Sampling rate in Hz.
        idle_ns: Time for sampling and reset in nanoseconds.
        tau_ns: List of unloaded time constants in nanoseconds.
        cdac_over_cdec: List of CDAC to decoupling capacitance ratios.

    Yields:
        A label, time constant, capacitance ratio, and reference model.
        For the ideal case, all three values after the label are None.
    """
    if not finite_real(idle_ns) or not 0 <= idle_ns < 1e9 / fs_hz:
        raise ValueError("idle_ns must be nonnegative and shorter than one sample")
    for axis in (tau_ns, cdac_over_cdec):
        if (not isinstance(axis, list) or not axis
                or any(not finite_real(v) or v <= 0 for v in axis)
                or len(set(axis)) != len(axis)):
            raise ValueError("Expected nonempty sweep axes with unique positive values")
    yield "ideal", None, None, None
    for i, (tau, ratio) in enumerate(product(tau_ns, cdac_over_cdec), 1):
        yield f"rc{i:02d}", tau, ratio, RCReference(fs_hz, idle_ns * 1e-9, tau * 1e-9, ratio)


def _measure_tone(path: Path, sar: SAR, ref: RCReference | None,
                  stimulus: tuple[float, ...], warmup: int, cycles: int) -> Spectrum:
    """Record consecutive sine samples and measure the spectrum after warm-up.

    Args:
        path: CSV file for all samples, including warm-up.
        sar: SAR ADC to test.
        ref: RC reference model, or None for an ideal source.
        stimulus: Input samples in LSBs, starting with the warm-up samples.
        warmup: Number of initial samples to skip in the FFT.
        cycles: Number of sine cycles in the remaining samples.

    Returns:
        SNDR, SFDR, and ENOB for the samples after warm-up.
    """
    deficit = 0.0
    codes = []
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("n", "vin_lsb", "start_deficit", "raw_bits", "code"))
        for n, vin in enumerate(stimulus, -warmup):
            out = sar.convert(vin, ref, deficit)
            writer.writerow((n, vin, deficit, out.raw_bits, out.code))
            deficit = out.next_deficit
            if n >= 0:
                codes.append(out.code)
    return spectrum(codes, cycles)


def _write_table(path: Path, rows: list[dict], header=None) -> None:
    """Write a CSV file using the given header or the keys of the first row."""
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=header or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _write_manifest(folder: Path) -> None:
    """Save the Python version and hashes of the source and input files."""
    package = Path(__file__).resolve().parent
    inputs = {p.relative_to(package.parent).as_posix(): p for p in package.rglob("*.py")}
    inputs.update({name: folder / name for name in ("params.toml", "sweep.toml")})
    # Normalize line endings so a Windows checkout and a Git blob agree.
    hashes = {name: sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
              for name, path in inputs.items()}
    manifest = {"python": python_version(), "sha256_lf": hashes}
    (folder / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def _experiment(folder: Path) -> int:
    """Run both SAR searches with each reference and save the results.

    Args:
        folder: Directory containing copies of params.toml and sweep.toml.

    Returns:
        Number of rows in sweep.csv, one per search and reference pair.
    """
    params = load_params(folder / "params.toml")
    config = tomllib.loads((folder / "sweep.toml").read_text(encoding="utf-8"))
    study = config.pop("study_id")
    if not isinstance(study, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", study):
        raise ValueError("Invalid study_id")
    tone = config.pop("tone")
    stimulus = coherent_sine(params.binary.levels, **tone)
    fs, idle = params.fs_hz, config["idle_ns"]
    searches = (params.binary, params.redundant)
    raw = folder / "local"
    raw.mkdir()
    summary, trials, metrics = [], [], []
    for label, tau, ratio, ref in _references(fs, **config):
        for sar in searches:
            k = len(sar.weights)
            run_id = f"{study}-{label}-k{k}"
            dt_ns = ref.bit_time(k) * 1e9 if ref else (1e9 / fs - idle) / k
            stats, decisions, centers = probe_centers(sar, ref)
            with (raw / f"{run_id}-centers.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(Center._fields)
                writer.writerows(centers)
            static = linearity(sar, ref)
            dynamic = _measure_tone(raw / f"{run_id}-sine.csv", sar, ref,
                                    stimulus, tone["warmup"], tone["cycles"])
            summary.append(dict(
                run_id=run_id, K=k, fs_Hz=fs, idle_ns=idle, bit_ns=dt_ns,
                tau_ns=tau, cdac_over_cdec=ratio, **asdict(stats),
                missing_codes=static.missing_codes, reversals=static.reversals,
            ))
            trials.extend(dict(run_id=run_id, compare_ns=d.trial * dt_ns, **asdict(d))
                          for d in decisions)
            metrics.append(dict(
                run_id=run_id, evidence_level="behavioral", fs_Hz=fs, K=k,
                fin_Hz=fs * tone["cycles"] / tone["n"], amplitude_dBFS=tone["amplitude_dbfs"],
                method="nominal", SNDR_dB=dynamic.sndr_db, SFDR_dB=dynamic.sfdr_db,
                ENOB_bit=dynamic.enob_bit, INL_peak_LSB=static.inl_peak_lsb,
                DNL_peak_LSB=static.dnl_peak_lsb,
                notes="Continuous sine, recovered static transfer. Conditions in sweep.csv.",
            ))
    faults = [dict(K=len(sar.weights), **asdict(row))
              for sar in searches for row in single_faults(sar)]
    _write_table(folder / "faults.csv", faults)
    _write_table(folder / "sweep.csv", summary)
    _write_table(folder / "trials.csv", trials)
    with METRICS_HEADER.open(newline="", encoding="utf-8-sig") as stream:
        _write_table(folder / "metrics.csv", metrics, next(csv.reader(stream)))
    return len(summary)


def run_sweep(params: Path, config: Path, out: Path) -> int:
    """Run the reference sweep and save the completed experiment in a new folder.

    Args:
        params: Path to the TOML file with ADC and calibration settings.
        config: Path to the TOML file with RC settings and sine wave parameters.
        out: Directory for input copies, raw samples, and summary tables.
            This path must not already exist.

    Returns:
        Number of cases run across both SAR searches.
    """
    if out.exists():
        raise FileExistsError(f"Choose a new results directory: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp) / "results"
        folder.mkdir()
        (folder / "params.toml").write_bytes(params.read_bytes())
        (folder / "sweep.toml").write_bytes(config.read_bytes())
        _write_manifest(folder)
        count = _experiment(folder)
        folder.rename(out)
    return count
