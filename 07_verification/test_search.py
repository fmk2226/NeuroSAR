"""Controlled faults and separate recovered and history-dependent probes."""

import unittest

from neurosar.config import load_params
from neurosar.metrics.search import probe_centers, single_faults
from neurosar.reference import RCReference


class TestSearchMetrics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = load_params()
        cls.searches = (cls.params.binary, cls.params.redundant)

    def test_zero_load_matches_ideal(self):
        ref = RCReference(self.params.fs_hz, 100e-9, 200e-9, 0)
        for sar in self.searches:
            ideal = probe_centers(sar, None)
            self.assertEqual(probe_centers(sar, ref), ideal)
            self.assertEqual(ideal.stats.fresh_errors, 0)
            self.assertEqual(ideal.stats.history_pairs, 0)
            self.assertEqual(ideal.rows[0].fresh_bits, "0" * len(sar.weights))

    def test_first_divergence_and_history(self):
        ref = RCReference(self.params.fs_hz, 100e-9, 200e-9, 0.02)
        for sar, errors, changed, example in zip(
            self.searches, (144, 280), ((4, 2, 2), (3, 2, 1)), (627, 637)
        ):
            stats, trials, rows = probe_centers(sar, ref)
            self.assertEqual(stats.fresh_errors, errors)
            self.assertEqual((stats.min_error_lsb, stats.max_error_lsb), (0, 3))
            self.assertEqual((stats.low_vs_fresh, stats.high_vs_fresh, stats.history_pairs), changed)
            self.assertEqual(stats.max_pair_delta_lsb, 1)
            self.assertGreater(stats.low_start_deficit, stats.high_start_deficit)
            row = rows[example]
            self.assertEqual((row.fresh, row.low, row.high), (example, example + 1, example))
            # Count each changed word once, even when multiple later digits differ.
            first = [0] * len(sar.weights)
            for row in rows:
                ideal = sar.convert(row.target + 0.5).raw_bits
                for i, (a, b) in enumerate(zip(ideal, row.fresh_bits)):
                    if a != b:
                        self.assertEqual((a, b), ("0", "1"))
                        first[i] += 1
                        break
            self.assertEqual([t.first_false_accept for t in trials], first)
            self.assertEqual(sum(first), errors)
            self.assertFalse(any(t.first_false_reject for t in trials))

    def test_both_histories_can_move_together(self):
        ref = RCReference(self.params.fs_hz, 100e-9, 200e-9, 0.01)
        stats, _, rows = probe_centers(self.params.binary, ref)
        self.assertEqual((stats.history_pairs, stats.low_vs_fresh, stats.high_vs_fresh), (0, 1, 1))
        self.assertEqual((rows[879].fresh, rows[879].low, rows[879].high), (879, 880, 880))

    def test_single_fault_recovery_on_reachable_prefixes(self):
        for sar in self.searches:
            for row in single_faults(sar):
                self.assertEqual(row.false_accepts + row.false_rejects, sar.levels)
                self.assertEqual(row.recovered_accepts, 0)
                # After a false rejection, later weights must span the target.
                i = row.trial - 1
                remaining = sum(sar.weights[i + 1:])
                recoverable = 0
                for target in range(sar.levels):
                    bits = sar.convert(target + 0.5).raw_bits
                    prefix = sum(w for b, w in zip(bits[:i], sar.weights) if b == "1")
                    recoverable += prefix + row.weight_lsb <= target <= prefix + remaining
                self.assertEqual(row.recovered_rejects, recoverable)
        counts = single_faults(self.params.redundant)
        self.assertEqual((counts[0].recovered_rejects, counts[0].false_rejects), (128, 576))
        self.assertEqual(sum(r.recovered_rejects for r in counts), 1855)
        self.assertEqual(sum(r.false_rejects for r in counts), 4733)
