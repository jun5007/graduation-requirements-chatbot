import unittest

from scripts.evaluate import CASES, HOLDOUT, evaluate
from gradbot.chat import DocumentIndex
from gradbot.rules import RULES


class EvaluationTest(unittest.TestCase):
    def test_calculations_match_hand_written_answers(self):
        scores, failures = evaluate()
        self.assertEqual(*scores["계산 정확도"], [item for item in failures if item.startswith("계산")])

    def test_relevant_documents_exist_and_are_approved(self):
        approved = {row["id"] for row in DocumentIndex(RULES["documents"]).rows}
        self.assertLessEqual({case["relevant"] for case in CASES["retrieval"] + HOLDOUT["retrieval"]}, approved)

    def test_holdout_does_not_repeat_development_questions(self):
        for kind in ("answers", "retrieval"):
            self.assertFalse({case["question"] for case in CASES[kind]} & {case["question"] for case in HOLDOUT[kind]})


if __name__ == "__main__":
    unittest.main()
