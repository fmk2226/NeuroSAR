import unittest
from fractions import Fraction

from neurosar.calibration import FeatureExtractor


class TestFeatures(unittest.TestCase):
    def setUp(self):
        self.extractor = FeatureExtractor((4, 2, 1), alpha=0.5, beta=0.25, msb_count=2)

    def test_history_and_causal_charge(self):
        first = self.extractor.step("101", 5.25)
        self.assertEqual(first, {
            "A": (5.25,), "B": (5.25, 0, 0),
            "C": (5.25, 0, 0, 0), "D": (5.25, 0, 0),
        })
        # 101 draws 16/64, (4 + 8)/64 and 3/64 from the nominal array.
        second = self.extractor.step("010", 2)
        self.assertEqual(second["D"], (2, 0.25 * 31 / 64, 2))
        third = self.extractor.step("011", 3)
        self.assertEqual(third["C"], (3, 2, 5.25, 0))
        self.assertEqual(third["D"], (3, 0.5 * second["D"][1] + 0.25 * 35 / 64, 0))

    def test_invalid_cycles_and_reset(self):
        first = self.extractor.step("111", 7)
        self.assertIsNone(self.extractor.step("", float("nan"), valid=False))
        for bits, code in [
            ("10", 2), ("1x0", 4), (101, 5), ("100", float("inf")),
            ("100", True), ("100", "4"), ("100", float("nan")),
        ]:
            with self.assertRaises(ValueError):
                self.extractor.step(bits, code)
        next_sample = self.extractor.step("000", 0)
        self.assertEqual(next_sample["C"], (0, 7, 0, 2))
        self.assertEqual(next_sample["D"], (0, 0.25 * 21 / 64, 2))
        self.extractor.reset()
        self.assertEqual(self.extractor.step("111", 7), first)

    def test_redundant_paths_with_the_same_code(self):
        # The two accepted unit capacitors draw 1/64 less than a single weight of 2.
        extractor = FeatureExtractor((2, 2, 1, 1, 1), alpha=0, beta=1, msb_count=2)
        extractor.step("10000", 2)
        charge1 = extractor.step("00110", 2)["D"][1]
        charge2 = extractor.step("00000", 0)["D"][1]
        self.assertEqual(charge1 - charge2, 1 / 64)

    def test_numeric_scalars(self):
        class Count(int):
            pass

        extractor = FeatureExtractor(
            (Count(4), Count(2), Count(1)),
            alpha=Fraction(1, 2), beta=Fraction(1, 4), msb_count=Count(2),
        )
        extractor.step("101", Fraction(21, 4))
        row = extractor.step("010", Count(2))
        self.assertEqual(row["C"], (2, 5.25, 0, 2))
        self.assertEqual(row["D"], (2, 31 / 256, 2))
        self.assertTrue(all(type(w) is int for w in extractor.weights))

    def test_invalid_configuration(self):
        for weights, alpha, beta, msbs in [
            ((4, 0), 0.1, 0, 1), ((1,), 1, 0, 1),
            ((1,), 0, float("nan"), 1), ((1,), 0, 1, 2),
            ((True,), 0, 1, 1), ((1,), True, 1, 1),
            ((1,), 0, False, 1), ((1,), 0, 1, True),
            ((1,), float("inf"), 1, 1), ((1,), 0, float("inf"), 1),
        ]:
            with self.assertRaises(ValueError):
                FeatureExtractor(weights, alpha=alpha, beta=beta, msb_count=msbs)
