"""Tests for the illustrative model only."""
import runpy
import unittest
from pathlib import Path

# Keep the standalone illustrative script independent of the shared models.
demo = runpy.run_path(str(Path(__file__).resolve().parents[1] / '01_behavioral_model' / 'demo.py'))
LEVELS, convert, probe = demo['LEVELS'], demo['convert'], demo['probe']


class TestSAR(unittest.TestCase):
    def test_all_codes(self):
        for code in range(LEVELS):
            self.assertEqual(convert(code + 0.5), (code, 0.0))

    def test_limits(self):
        self.assertEqual(convert(0)[0], 0)
        self.assertEqual(convert(LEVELS)[0], LEVELS - 1)
        with self.assertRaises(ValueError):
            convert(-1)

    def test_recovery(self):
        self.assertEqual(convert(511.5, 0.01, 0.005, 0.0)[0], 511)

    def test_history_control(self):
        runs = list(probe())
        self.assertEqual(len(runs), 260)
        for model in ('ideal', 'toy_rc'):
            codes = [r[5] for r in runs if r[0] == model]
            self.assertEqual(codes[::2] == codes[1::2], model == 'ideal')


if __name__ == '__main__':
    unittest.main()
