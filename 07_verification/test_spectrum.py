"""Independent stimuli and analytical power checks for coherent ADC spectra."""

from math import cos, inf, log10, sin, tau
import unittest

from neurosar.config import load_params
from neurosar.metrics.spectrum import coherent_sine, spectrum


class TestSpectrum(unittest.TestCase):
    def test_amplitude_phase_and_warmup(self):
        record = coherent_sine(1024, 8, 3, 0, 0)
        self.assertEqual((min(record), record[0], max(record)), (0, 512, 1024))
        self.assertEqual(coherent_sine(1024, 8, 3, 0, 11), record[-3:] + record * 2)
        half = coherent_sine(1024, 8, 3, -20 * log10(2), 2)
        for i, vin in enumerate(half, start=-2):
            self.assertAlmostEqual(vin, 512 + 256 * sin(tau * 3 * i / 8))

    def test_harmonics_aliasing_and_nyquist(self):
        # Harmonic 3 folds to bin 31. The alternating component has power 3².
        angles = (tau * 11 * i / 64 for i in range(64))
        codes = (512 + 12 * sin(t) + 3 * cos(2 * t) + 4 * sin(3 * t) + 3 * (-1)**i
                 for i, t in enumerate(angles))
        result = spectrum(codes, 11)
        sndr = 10 * log10(72 / (4.5 + 8 + 9))
        self.assertAlmostEqual(result.sndr_db, sndr, places=11)
        self.assertAlmostEqual(result.sfdr_db, 10 * log10(72 / 9), places=11)
        self.assertAlmostEqual(result.enob_bit, (sndr - 1.76) / 6.02, places=11)

    def test_ideal_searches_match(self):
        params = load_params()
        values = coherent_sine(1024, 4096, 151, -0.5, 0)
        results = [spectrum((sar.convert(x).code for x in values), 151)
                   for sar in (params.binary, params.redundant)]
        self.assertEqual(results[0], results[1])
        self.assertAlmostEqual(results[0].sndr_db, 61.46, delta=0.5)
        self.assertGreater(results[0].sfdr_db, results[0].sndr_db)

    def test_zero_noise_and_invalid_records(self):
        self.assertEqual(spectrum([0, 1, 0, -1], 1).sndr_db, inf)
        for codes in ([], [1] * 8, [0, 1, 0, inf], [1, 1, False, -1]):
            with self.assertRaises(ValueError):
                spectrum(codes, 1)
        for n, k in [(6, 1), (8, 0), (8, 2), (8, 4), (8, 5), (8, True), (8, 1.5)]:
            with self.assertRaises(ValueError):
                spectrum(range(n), k)
            with self.assertRaises(ValueError):
                coherent_sine(1024, n, k, 0, 0)
        for levels, amplitude, warmup in [
            (0, 0, 0), (8, 1, 0), (8, -inf, 0), (8, float("nan"), 0),
            (8, 0, -1), (8, 0, 2.5), (8, 0, False),
        ]:
            with self.assertRaises(ValueError):
                coherent_sine(levels, 8, 3, amplitude, warmup)
