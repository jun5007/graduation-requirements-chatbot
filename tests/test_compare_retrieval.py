import unittest

from scripts.compare_retrieval import build_report, paired_counts, wilson


class RetrievalComparisonTest(unittest.TestCase):
    def test_same_holdout_returns_consistent_paired_counts(self):
        report = build_report()
        m, p = report["metrics"], report["paired_top1"]
        self.assertEqual(m["char"]["total"], 22)
        self.assertEqual(m["word"]["total"], 22)
        self.assertEqual(sum(p.values()), 22)
        self.assertEqual(p["both"] + p["char_only"], m["char"]["top1"])
        self.assertEqual(p["both"] + p["word_only"], m["word"]["top1"])
        self.assertEqual((m["char"]["top1"], m["word"]["top1"]), (17, 6))

    def test_wilson_bounds_and_empty_case(self):
        self.assertIsNone(wilson(0, 0))
        for k in (0, 1, 5, 10):
            low, high = wilson(k, 10)
            self.assertLessEqual(low, k/10 + 1e-12)
            self.assertGreaterEqual(high, k/10 - 1e-12)
            self.assertGreaterEqual(low, 0)
            self.assertLessEqual(high, 1)

    def test_paired_counts(self):
        rows = [{"char_rank": c, "word_rank": w} for c,w in [(1,1),(1,0),(0,1),(2,3)]]
        self.assertEqual(paired_counts(rows), {"both":1,"char_only":1,"word_only":1,"neither":1})
