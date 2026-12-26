import unittest

from scripts.evaluate import CASES, evaluate
from gradbot.chat import DocumentIndex
from gradbot.rules import RULES


class EvaluationTest(unittest.TestCase):
    def test_calculations_match_hand_written_answers(self):
        scores, failures = evaluate()
        self.assertEqual(*scores["계산 정확도"], [item for item in failures if item.startswith("계산")])

    def test_relevant_documents_exist_and_are_approved(self):
        approved = {row["id"] for row in DocumentIndex(RULES["documents"]).rows}
        self.assertLessEqual({case["relevant"] for case in CASES["retrieval"]}, approved)


if __name__ == "__main__":
    unittest.main()
