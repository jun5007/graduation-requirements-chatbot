import unittest

import pandas as pd

from gradbot.chat import UNRELATED, DocumentIndex, answer, parse_cohorts
from gradbot.rules import RULES


class ChatTest(unittest.TestCase):
    def setUp(self):
        self.index = DocumentIndex(RULES["documents"])

    def ask(self, question, **options):
        return answer(question, self.index, **options)["text"]

    def test_parse_cohorts(self):
        for question, expected in (("2022학번", ([2022], [])), ("22학번", ([2022], [])), ("20220000", ([2022], [])),
                                   ("2022학번이 아니고 2023학번", ([2023], [2022])), ("2022학번 말고 2020학번", ([2020], [2022])),
                                   ("2022학번과 2023학번 비교", ([2022, 2023], [])), ("2026년 공지", ([], [])), ("졸업학점", ([], []))):
            with self.subTest(question=question):
                self.assertEqual(parse_cohorts(question), expected)

    def test_answers_use_the_right_cohort(self):
        self.assertIn("126학점", self.ask("2022학번 졸업학점은?"))
        for topic in ("전공학점", "중핵교양", "필수과목"):
            text = self.ask(f"2023학번 {topic} 기준은?")
            self.assertIn("판단 불가", text)
            self.assertNotIn("2022학번", text)
        self.assertIn("입학 학번을", self.ask("졸업학점은?"))
        self.assertIn("126학점", self.ask("졸업학점은?", year=2022))
        self.assertIn("판단 불가", self.ask("2023학번 졸업학점은?", year=2022))

    def test_compound_question(self):
        text = self.ask("2022학번 졸업학점과 중핵교양, 봉사 기준")
        for expected in ("126학점", "언어와문화", "30시간"):
            self.assertIn(expected, text)

    def test_required_lists(self):
        major, both = self.ask("2022학번 필수 전공과목"), self.ask("2022학번 필수 전공과목과 필수 교양과목")
        self.assertIn("DS101", major)
        self.assertNotIn("GE101", major)
        self.assertTrue("DS101" in both and "GE101" in both)

    def test_course_question_does_not_invent_semester(self):
        text = self.ask("기계학습입문은 몇 학기에 개설돼?")
        self.assertIn("2학년", text)
        self.assertIn("개설 학기는 등록된 자료가 없어", text)

    def test_missing_required_courses(self):
        frame = pd.read_csv("data/courses_sample.csv", dtype=str, keep_default_na=False)
        text = self.ask("내가 아직 안 들은 필수과목은?", year=2022, courses=frame)
        self.assertIn("DS103 이산수학입문: 미이수", text)
        self.assertIn("DS203 기계학습입문: 수강 중", text)
        self.assertNotIn("DS101", text)
        self.assertIn("파일을 올리면", self.ask("미이수 필수과목", year=2022))

    def test_overview_question_lists_every_requirement(self):
        for question in ("22학번 졸업하려면 뭐가 필요해?", "2022학번 졸업요건 알려줘", "2022학번 졸업 조건이 뭐야?"):
            with self.subTest(question=question):
                text = self.ask(question)
                for expected in ("126학점", "언어와문화", "DS101", "GE101", "70점", "인성 20점", "안전교육", "30시간", "학과활동은 4회", "160점"):
                    self.assertIn(expected, text)
        unknown = self.ask("2023학번 졸업하려면 뭐가 필요해?")
        self.assertIn("판단 불가", unknown)
        self.assertNotIn("126학점", unknown)
        self.assertIn("입학 학번을", self.ask("졸업하려면 뭐가 필요해?"))

    def test_overview_does_not_replace_specific_questions(self):
        self.assertNotIn("DS101", self.ask("22학번 졸업하려면 총 몇 학점 들어야 해?"))
        self.assertNotIn("126학점", self.ask("22학번 졸업하려면 봉사 몇 시간 해야 해?"))
        self.assertNotIn("126학점", self.ask("22학번 졸업사진은 언제 찍어?"))

    def test_activity_points(self):
        for question, expected in (("경진대회 상 받으면 몇 점이야?", "경진대회 40점"), ("인턴십 점수는?", "인턴 60점"), ("인턴 하면 몇 점이야?", "인턴 60점"),
                                   ("오픈소스 활동도 점수에 포함돼?", "오픈소스 20점"), ("논문 쓰면 몇 점?", "논문 80점")):
            with self.subTest(question=question):
                text = self.ask(question)
                self.assertIn(expected, text)
                self.assertIn("확인이 필요", text)
        for question in ("경진대회 추천해줘", "인턴십 장점이 뭐야?"):
            self.assertEqual(self.ask(question), UNRELATED)
        self.assertNotIn("프로젝트 40점", self.ask("종합프로젝트는 몇 점 받아야 해?"))

    def test_unrelated_question(self):
        self.assertEqual(answer("오늘 날씨", self.index), {"text": UNRELATED, "hits": []})

    def test_search_filters_cohort_and_approval(self):
        ids = lambda question, years=(): [hit["id"] for hit in self.index.search(question, years, limit=9)]
        self.assertEqual(ids("졸업학점 교양 전공 최소학점", [2022])[0], "credit-2022")
        self.assertEqual(ids("2022학번이 꼭 들어야 하는 과목은?", [2022])[0], "courses-2022")
        self.assertEqual(ids("1학년 때 뭐 들어야 돼?")[0], "courses-2022")
        self.assertTrue(ids("22학번", [2022]))
        self.assertNotIn("credit-2022", ids("졸업학점 교양 전공 최소학점", [2023]))
        self.assertNotIn("draft-2027", ids("2027년 졸업인증 개편"))
        self.index.approve("draft-2027")
        self.assertEqual(ids("2027년 졸업인증 개편")[0], "draft-2027")
        self.assertFalse(next(d for d in RULES["documents"] if d["id"] == "draft-2027")["approved"])


if __name__ == "__main__":
    unittest.main()
