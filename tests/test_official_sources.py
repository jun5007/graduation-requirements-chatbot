import unittest
from gradbot.chat import DocumentIndex
from scripts.evaluate_official_sources import build_report, CASES, DOCS

class OfficialSourcesTests(unittest.TestCase):
    def test_empty_index_and_unapproved_only(self):
        for docs in ([], [{"id": "private", "title": "위험", "text": "학점", "approved": False}]):
            index = DocumentIndex(docs)
            self.assertEqual(index.search("학점"), [])
    def test_approval_rebuilds_empty_index(self):
        index = DocumentIndex([{"id": "d", "title": "학점", "text": "학점 정보", "approved": False, "years": []}])
        index.approve("d")
        self.assertEqual(index.search("학점")[0]["id"], "d")
        self.assertEqual(index.search(" "), [])
    def test_real_source_pilot_separate_from_rules(self):
        report = build_report()
        self.assertEqual(len(CASES), 12)
        self.assertEqual(len(DOCS), 6)
        self.assertEqual(len(report["source_urls"]), 3)
        for value in report["metrics"].values():
            self.assertEqual(value["total"], 12)
            self.assertLessEqual(value["top1"], value["top3"])
            self.assertLessEqual(value["top3"], 12)
            self.assertGreaterEqual(value["mrr_at_3"], 0)
            self.assertLessEqual(value["mrr_at_3"], 1)
