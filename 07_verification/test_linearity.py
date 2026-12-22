"""Checks for static transfer edges, missing codes and nonmonotonic searches."""

from itertools import pairwise
from math import exp, nextafter
import unittest

from neurosar.adc import SAR
from neurosar.config import load_params
from neurosar.metrics.linearity import linearity
from neurosar.reference import RCReference


class TestLinearity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = load_params()
        cls.searches = (cls.params.binary, cls.params.redundant)

    def test_ideal_transitions(self):
        for sar in self.searches:
            result = linearity(sar)
            self.assertEqual(result.edges_lsb, tuple(range(sar.levels + 1)))
            self.assertEqual((result.inl_peak_lsb, result.dnl_peak_lsb), (0, 0))
            self.assertEqual((result.missing_codes, result.reversals), (0, 0))

    def test_single_trial_has_two_endpoint_bins(self):
        # q = 1/4, load = 2 and the trial lasts one unloaded time constant.
        result = linearity(SAR(1, (1,)), RCReference(1, 0, 1, 4))
        shift = 0.5 * exp(-0.5)
        self.assertAlmostEqual(result.edges_lsb[1], 1 - shift)
        self.assertAlmostEqual(result.inl_peak_lsb, shift)
        self.assertAlmostEqual(result.dnl_peak_lsb, shift)

    def test_each_nonempty_bin_and_skipped_codes(self):
        ref = RCReference(self.params.fs_hz, 100e-9, 200e-9, 0.02)
        for sar, missing in zip(self.searches, (21, 25)):
            result = linearity(sar, ref)
            self.assertEqual((result.missing_codes, result.reversals), (missing, 0))
            self.assertEqual(len(result.edges_lsb), sar.levels + 1)
            self.assertGreater(result.inl_peak_lsb, 2)
            self.assertGreater(result.dnl_peak_lsb, 2)
            skipped = 0
            for code, (lo, hi) in enumerate(pairwise(result.edges_lsb)):
                self.assertLessEqual(lo, hi)
                if lo == hi:
                    skipped += 1
                    continue
                self.assertEqual(sar.convert(lo, ref).code, code)
                self.assertEqual(sar.convert(nextafter(hi, lo), ref).code, code)
            self.assertEqual(skipped, missing)

    def test_different_words_for_one_bin(self):
        sar = self.params.redundant
        ref = RCReference(self.params.fs_hz, 100e-9, 50e-9, 0.02)
        result = linearity(sar, ref)
        self.assertEqual((result.missing_codes, result.reversals), (0, 0))
        lo, hi = result.edges_lsb[658:660]
        first, last = sar.convert(lo, ref), sar.convert(nextafter(hi, lo), ref)
        self.assertEqual((first.code, last.code), (658, 658))
        self.assertNotEqual(first.raw_bits, last.raw_bits)

    def test_reversal_invalidates_ordered_metrics(self):
        sar = self.params.redundant
        ref = RCReference(self.params.fs_hz, 100e-9, 800e-9, 0.1)
        self.assertEqual(sar.convert(685, ref).code, 708)
        self.assertEqual(sar.convert(685.2, ref).code, 704)
        result = linearity(sar, ref)
        self.assertEqual((result.missing_codes, result.reversals), (533, 1))
        self.assertEqual(result.edges_lsb, ())
        self.assertIsNone(result.inl_peak_lsb)
        self.assertIsNone(result.dnl_peak_lsb)
