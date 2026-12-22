"""End-to-end checks for matched sweeps and replayable output files."""

import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from neurosar.config import DEFAULT_PARAMS, load_params
from neurosar.metrics.spectrum import spectrum
from neurosar.reference import RCReference
from neurosar.sweep import METRICS_HEADER, run_sweep


STUDY = """study_id = "probe"
idle_ns = 100
tau_ns = [200, 800]
cdac_over_cdec = [0.02, 0.1]
[tone]
n = 64
cycles = 7
amplitude_dbfs = -0.5
warmup = 8
"""


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


class TestSweep(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = Path(tmp.name) / "study.toml"
        self.config.write_text(STUDY, encoding="utf-8")
        self.out = Path(tmp.name) / "results"

    def test_archive_and_continuous_history(self):
        self.assertEqual(run_sweep(DEFAULT_PARAMS, self.config, self.out), 10)
        for name, src in (("params.toml", DEFAULT_PARAMS), ("sweep.toml", self.config)):
            self.assertEqual((self.out / name).read_bytes(), src.read_bytes())
        manifest = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        source = "neurosar/metrics/search.py"
        digest = sha256(Path(source).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        self.assertEqual(manifest["sha256_lf"][source], digest)

        summary = read_rows(self.out / "sweep.csv")
        metrics = read_rows(self.out / "metrics.csv")
        self.assertEqual(len({row["run_id"] for row in summary}), 10)
        with METRICS_HEADER.open(newline="", encoding="utf-8-sig") as stream:
            self.assertEqual(list(metrics[0]), next(csv.reader(stream)))
        self.assertEqual(len(read_rows(self.out / "trials.csv")), 110)
        self.assertEqual(len(read_rows(self.out / "faults.csv")), 22)
        params = load_params()
        for row, result in zip(summary, metrics, strict=True):
            run = row["run_id"]
            self.assertEqual(run, result["run_id"])
            self.assertEqual(int(row["K"]) * float(row["bit_ns"]) + float(row["idle_ns"]), 1000)
            self.assertEqual(result["P_total_uW"], "")
            self.assertEqual(result["INL_peak_LSB"] == "", int(row["reversals"]) > 0)
            self.assertEqual(result["DNL_peak_LSB"] == "", int(row["reversals"]) > 0)
            sar = params.binary if row["K"] == "10" else params.redundant
            ref = None
            if row["tau_ns"]:
                ref = RCReference(params.fs_hz, 100 * 1e-9, float(row["tau_ns"]) * 1e-9,
                                  float(row["cdac_over_cdec"]))
            record = read_rows(self.out / "local" / f"{run}-sine.csv")
            self.assertEqual([int(s["n"]) for s in record], list(range(-8, 64)))
            start = 0.0
            for sample in record:
                self.assertEqual(float(sample["start_deficit"]), start)
                out = sar.convert(float(sample["vin_lsb"]), ref, start)
                self.assertEqual((sample["raw_bits"], int(sample["code"])), (out.raw_bits, out.code))
                start = out.next_deficit
            expected = spectrum((int(s["code"]) for s in record[8:]), 7)
            self.assertEqual(float(result["SNDR_dB"]), expected.sndr_db)
        self.assertEqual(summary[-1]["reversals"], "1")
        self.assertEqual(metrics[-1]["INL_peak_LSB"], "")

    def test_invalid_grid_and_existing_archive(self):
        for before, after in (("[200, 800]", "[]"), ("200, 800", "200, 200"),
                              ("0.02", "-0.02"), ("0.02", "nan"), ("100", "1000"),
                              ("100", "false"), ("probe", "../bad"), ("cycles = 7", "cycles = 2")):
            self.config.write_text(STUDY.replace(before, after), encoding="utf-8")
            with self.assertRaises(ValueError):
                run_sweep(DEFAULT_PARAMS, self.config, self.out)
            self.assertFalse(self.out.exists())
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            run_sweep(DEFAULT_PARAMS, self.config, self.out)
        self.assertEqual(list(self.out.iterdir()), [])
