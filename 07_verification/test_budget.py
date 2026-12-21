import unittest
from fractions import Fraction

from neurosar.metrics.budget import calibration_budget, mlp_cost


class TestBudget(unittest.TestCase):
    def test_dense_layers(self):
        for shape, parameters, macs in [
            ((3, 2, 1), 11, 8), ((3, 4, 1), 21, 16), ((4, 4, 1), 25, 20),
            ((4, 8, 1), 49, 40), ((4, 16, 1), 97, 80),
        ]:
            with self.subTest(shape=shape):
                cost = mlp_cost(shape)
                self.assertEqual(cost.parameters, parameters)
                self.assertEqual(cost.macs_per_sample, macs)

    def setUp(self):
        self.case = dict(baseline_uw=100, core_uw=60, ref_uw=30, overhead_uw=2,
                         fs_hz=1_000_000, macs_per_sample=40)

    def test_mac_limit(self):
        budget = calibration_budget(**self.case)
        self.assertEqual(budget.calibration_uw, 10)
        self.assertEqual(budget.mac_uw, 8)
        self.assertAlmostEqual(budget.pj_per_mac, 0.2)
        self.case.update(fs_hz=5_000_000, overhead_uw=0)
        self.assertAlmostEqual(calibration_budget(**self.case).pj_per_mac, 0.05)

    def test_no_available_energy(self):
        for extra in (0, 3):
            self.case.update(core_uw=68 + extra)
            budget = calibration_budget(**self.case)
            self.assertEqual(budget.mac_uw, -extra)
            self.assertIsNone(budget.pj_per_mac)
        self.case.update(baseline_uw=0.8, core_uw=0.6, ref_uw=0.1, overhead_uw=0.1)
        self.assertIsNone(calibration_budget(**self.case).pj_per_mac)

    def test_numeric_scalars(self):
        class Count(int):
            def __mul__(self, other):
                raise AssertionError("Convert fixed-width integers before multiplication")

        self.assertEqual(mlp_cost((Count(4), Count(8), Count(1))), (49, 40))
        self.case.update(fs_hz=Count(1_000_000), macs_per_sample=Count(40))
        self.assertAlmostEqual(calibration_budget(**self.case).pj_per_mac, 0.2)
        third = Fraction(1, 3)
        self.case.update(baseline_uw=1, core_uw=third, ref_uw=third, overhead_uw=third)
        self.assertIsNone(calibration_budget(**self.case).pj_per_mac)

    def test_invalid_parameters(self):
        for shape in [(3, 2), (1, 0, 1), (1, 2.5, 1), (True, 4, 1)]:
            with self.assertRaises(ValueError):
                mlp_cost(shape)
        for key, value in [
            ("baseline_uw", -1), ("ref_uw", float("nan")), ("overhead_uw", -1),
            ("fs_hz", 0), ("fs_hz", float("inf")), ("macs_per_sample", 0),
            ("baseline_uw", True), ("ref_uw", "3"), ("core_uw", float("inf")),
            ("fs_hz", True), ("macs_per_sample", True), ("macs_per_sample", 1.5),
        ]:
            with self.assertRaises(ValueError):
                calibration_budget(**{**self.case, key: value})
