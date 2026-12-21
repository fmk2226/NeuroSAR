"""Checks for the two configured searches and the normalized RC experiment."""

from math import exp, nextafter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from neurosar.adc import SAR
from neurosar.calibration import FeatureExtractor
from neurosar.config import DEFAULT_PARAMS, load_params
from neurosar.fixedpoint import reconstruct
from neurosar.reference import RCReference, switching_charge


class TestSARSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = load_params()
        cls.searches = (cls.params.binary, cls.params.redundant)

    def test_ideal_edges_centers_and_reconstruction(self):
        for sar, k in zip(self.searches, (10, 12)):
            self.assertEqual(sar.levels, 1024)
            self.assertEqual(len(sar.weights), k)
            self.assertEqual(sar.convert(0).raw_bits, "0" * k)
            self.assertEqual(sar.convert(sar.levels).code, 1023)
            for target in range(sar.levels):
                for vin in (target, target + 0.5, nextafter(target + 1, 0)):
                    out = sar.convert(vin)
                    self.assertEqual(out.code, target)
                    self.assertEqual(len(out.raw_bits), k)
                    self.assertEqual(reconstruct(out.raw_bits, sar.weights), target)
                    self.assertEqual(out.decision_deficits, (0.0,) * k)
                    self.assertEqual(out.next_deficit, 0)
                    if k == 10:
                        self.assertEqual(out.raw_bits, f"{target:010b}")

    def test_overlap_is_directional(self):
        self.assertEqual(self.params.binary.overlap, (0,) * 10)
        sar = self.params.redundant
        self.assertEqual(sar.overlap, (128, 64, 32, 16, 8, 4, 4, 2, 1, 1, 1, 0))
        # The first trial can be accepted too early. Positive later weights
        # cannot reduce a retained 448 to 447 despite the overlap above 448.
        ref = RCReference(self.params.fs_hz, 100e-9, 200e-9, 0.02)
        self.assertEqual(sar.convert(447.5).code, 447)
        self.assertEqual(sar.convert(447.5, ref).raw_bits, "100000000000")

    def test_invalid_inputs(self):
        for weights in [(5, 1, 1), (4, 1, 1), (4, 3, 0), (4.0, 2, 1)]:
            with self.assertRaises(ValueError):
                SAR(3, weights)
        for vin in (-0.1, 1024.1, float("nan")):
            with self.assertRaises(ValueError):
                self.params.binary.convert(vin)
        for bits in ("10", "1x0", "1111"):
            with self.assertRaises(ValueError):
                reconstruct(bits, (4, 2, 1))
        self.assertEqual(reconstruct("101", (16, 8, 4), offset=-2), 18)

    def test_external_configuration(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.toml"
            text = DEFAULT_PARAMS.read_text(encoding="utf-8")
            path.write_text(text.replace("1_000_000", "5_000_000"), encoding="utf-8")
            self.assertEqual(load_params(path).fs_hz, 5_000_000)
            path.write_text(text.replace("msb_count = 4", "msb_count = 13"), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_params(path)

    def test_common_time_budget_and_charge(self):
        self.assertEqual(switching_charge(0, 512, 1024), (0.25, 0))
        self.assertEqual(switching_charge(512, 256, 1024), (1/16, 1/8))
        ref = RCReference(self.params.fs_hz, 100e-9, 200e-9, 0.02)
        for sar in self.searches:
            k = len(sar.weights)
            self.assertAlmostEqual(k * ref.bit_time(k) + ref.idle_s, 1e-6, places=15)
        first = self.params.binary.convert(0, ref).decision_deficits[0]
        expected = 0.005 / 1.005 * exp(-90 / (200 * 1.005))
        self.assertAlmostEqual(first, expected)
        self.assertAlmostEqual(ref.recover_idle(0.1), 0.1 * exp(-0.5))
        for idle, tau, ratio in [(-1, 1, 1), (1e-6, 1, 1), (0, 0, 1), (0, 1, -1)]:
            with self.assertRaises(ValueError):
                RCReference(self.params.fs_hz, idle, tau, ratio)

    def test_final_switch_back_and_charge_proxy(self):
        ref = RCReference(self.params.fs_hz, 100e-9, 200e-9, 0.02)
        for sar in self.searches:
            # Identical trials through the last comparison, then reject vs keep.
            reject = sar.convert(1022.5, ref)
            keep = sar.convert(1023.5, ref)
            self.assertEqual(keep.raw_bits, "1" * len(sar.weights))
            self.assertEqual(reject.raw_bits, keep.raw_bits[:-1] + "0")
            self.assertEqual(reject.decision_deficits, keep.decision_deficits)

            a, f = 1022 / 1024, 1 / 1024
            d = keep.decision_deficits[-1]
            idle = exp(-ref.idle_s / ref.tau_s)
            r = ref.cdac_over_cdec
            jump = (1 - d) * r * a * f / (1 + r * a * (1 - a))
            self.assertAlmostEqual(keep.next_deficit, d * idle, places=15)
            self.assertAlmostEqual(reject.next_deficit, (d + jump) * idle, places=15)

            # Unit gain and zero memory expose q[n] at the next valid sample.
            features = FeatureExtractor(sar.weights, alpha=0, beta=1,
                                        msb_count=self.params.msb_count)
            features.step(reject.raw_bits, reject.code)
            q_reject = features.step(keep.raw_bits, keep.code)["D"][1]
            q_keep = features.step(keep.raw_bits, keep.code)["D"][1]
            self.assertEqual(q_reject - q_keep, a * f)

    def test_fixed_threshold_droop_direction(self):
        ref = RCReference(self.params.fs_hz, 100e-9, 200e-9, 0.02)
        for sar in self.searches:
            first = sar.convert(0, ref).decision_deficits[0]
            threshold = sar.weights[0] * (1 - first)
            self.assertEqual(sar.convert(nextafter(threshold, 0), ref).raw_bits[0], "0")
            self.assertEqual(sar.convert(threshold, ref).raw_bits[0], "1")
            errors = [sar.convert(i + 0.5, ref).code - i for i in range(sar.levels)]
            self.assertGreaterEqual(min(errors), 0)
            self.assertGreater(max(errors), 0)

    def test_reference_history_and_digital_replay(self):
        for sar in self.searches:
            features = FeatureExtractor(sar.weights, alpha=0.5, beta=0.01,
                                        msb_count=self.params.msb_count)
            for ratio in (0, 0.02):
                ref = RCReference(self.params.fs_hz, 100e-9, 200e-9, ratio)
                starts = [sar.convert(v, ref).next_deficit for v in (0.5, 1023.5)]
                pairs = [(sar.convert(i + 0.5, ref, starts[0]).code,
                          sar.convert(i + 0.5, ref, starts[1]).code) for i in range(1024)]
                if ratio == 0:
                    self.assertEqual(pairs, [(i, i) for i in range(1024)])
                else:
                    self.assertTrue(any(low != high for low, high in pairs))
            # Only the recorded digits and nominal reconstruction reach the extractor.
            for i, vin in enumerate((0.5, 777.5)):
                bits = sar.convert(vin).raw_bits
                row = features.step(bits, reconstruct(bits, sar.weights))
                self.assertEqual(row["D"][1] > 0, i > 0)
