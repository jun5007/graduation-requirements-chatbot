import io
import unittest

import pandas as pd

from gradbot.rules import (RULES, apply_replacements, credit_totals, diagnose, diagnose_certification, diagnose_competency,
                           diagnose_core, diagnose_credits, diagnose_required, diagnose_service, normalize_courses,
                           read_course_file, select_student, split_courses)

COLUMNS = ["학번", "교과목코드", "교과목명", "이수구분", "학점", "성적", "중핵교양영역", "이수학기", "이수상태", "수강중"]


def row(code, name="가상과목", category="전공선택", credits=3, grade="A", area="", semester="2024-1", status="", current="", sid="V1"):
    return [sid, code, name, category, credits, grade, area, semester, status, current]


def courses(*rows):
    return normalize_courses(pd.DataFrame(rows, columns=COLUMNS))


def earned(frame):
    return credit_totals(split_courses(frame)[0])[0]["total"]


def complete_rows():
    names = {"major_foundation": "전공기초", "liberal_common": "교양공통", "liberal_area": "교양영역"}
    rows = [row(c["code"], c["name"], names[c["category"]], c["credits"], area="언어와문화" if c["code"] == "GE201" else "")
            for c in RULES["required_courses"]["2022"]]
    return rows + [row("C2", category="교양영역", area="사회탐구"), row("C3", category="교양영역", area="자연탐구"),
                   row("LE", category="교양선택", credits=9)] + [row(f"E{i}", credits=14) for i in range(5)]


COMPLETE = {"certification": {"scores": {"인성": 20, "창의": 30, "국제": 20},
                              "activities": {"진로상담": True, "안전교육": True, "졸업지도": True}},
            "service_hours": 30, "service_steps": {"사전교육": True, "평가교육": True, "사회참여 교과": True},
            "activity_count": 4, "competency": {"applies": True, "certified": True}}


def run(rows, year=2022, **changes):
    return diagnose(pd.DataFrame(rows, columns=COLUMNS), year, **{**COMPLETE, **changes})


class RuleDataTest(unittest.TestCase):
    def test_credit_rules_add_up(self):
        rule, required = RULES["credits"]["2022"], RULES["required_courses"]["2022"]
        self.assertEqual(rule["liberal_total"], rule["liberal_common"] + rule["liberal_area"] + rule["liberal_elective"])
        self.assertEqual(rule["major_total"], rule["major_foundation"] + rule["major_elective"])
        for key in ("major_foundation", "liberal_common"):
            self.assertEqual(rule[key], sum(c["credits"] for c in required if c["category"] == key))

    def test_documents_agree_with_rules(self):
        text = {d["id"]: d["text"] for d in RULES["documents"]}
        rule = RULES["credits"]["2022"]
        for value in (rule["total"], rule["liberal_total"], rule["major_total"], rule["major_foundation"], rule["major_elective"]):
            self.assertIn(str(value), text["credit-2022"])
        for course in RULES["required_courses"]["2022"]:
            self.assertIn(course["name"], text["courses-2022"])
        for cert in RULES["certification"]:
            self.assertIn(f"{cert['total']}점", text["cert-all"])
        self.assertIn(f"{RULES['service']['hours']}시간", text["service"])


class CourseFileTest(unittest.TestCase):
    def test_csv_encodings_and_xlsx(self):
        frame = pd.DataFrame([row("X1")], columns=COLUMNS)
        for encoding in ("utf-8-sig", "cp949"):
            self.assertEqual(len(read_course_file(frame.to_csv(index=False).encode(encoding), "a.csv")), 1)
        buffer = io.BytesIO()
        frame.to_excel(buffer, index=False)
        self.assertEqual(len(read_course_file(buffer.getvalue(), "a.XLSX")), 1)

    def test_blank_codes_do_not_merge_different_courses(self):
        frame = pd.DataFrame([row("", "과목가"), row("", "과목나")], columns=COLUMNS)
        loaded = normalize_courses(read_course_file(frame.to_csv(index=False).encode("utf-8"), "a.csv"))
        self.assertEqual(earned(loaded), 6)
        self.assertEqual(earned(normalize_courses(pd.read_csv(io.StringIO(frame.to_csv(index=False))))), 6)

    def test_bad_input_is_rejected(self):
        with self.assertRaises(ValueError):
            read_course_file(b"x", "a.txt")
        with self.assertRaises(ValueError):
            normalize_courses(pd.DataFrame({"과목명": ["x"]}))
        for credits in (-3, "셋", "", float("inf")):
            with self.subTest(credits=credits), self.assertRaises(ValueError):
                courses(row("X1", credits=credits))

    def test_students_are_not_mixed(self):
        frame = courses(row("A1", sid="S1"), row("A2", sid="S2", credits=6))
        with self.assertRaises(ValueError) as caught:
            select_student(frame)
        self.assertNotIn("S1", str(caught.exception))
        self.assertEqual(earned(select_student(frame, "S1")), 3)
        with self.assertRaises(ValueError):
            select_student(frame, "S3")


class CreditTest(unittest.TestCase):
    def test_uncounted_courses(self):
        for change in ({"grade": "F0"}, {"grade": "NP"}, {"grade": "W"}, {"grade": "불합격"}, {"status": "수강취소"},
                       {"status": "미수강"}, {"grade": ""}, {"grade": "X"}, {"status": "미확정"}, {"grade": "", "current": "Y"}):
            with self.subTest(change=change):
                self.assertEqual(earned(courses(row("X1", **change))), 0)

    def test_retake_counts_once(self):
        self.assertEqual(earned(courses(row("X1", grade="C0", semester="2023-1"), row("X1", semester="2024-1"))), 3)
        frame = courses(row("X1"), row("X1", grade="", semester="2025-1", current="Y"))
        self.assertEqual([len(part) for part in split_courses(frame)], [1, 0])

    def test_each_minimum_is_checked(self):
        table = diagnose_credits(courses(row("M", credits=30), row("M2", credits=30)), 2022)["table"].set_index("구분")
        self.assertEqual(table.loc["전공선택", "부족"], 4)
        self.assertEqual(table.loc["전체학점", "부족"], 66)

    def test_unknown_category_and_year(self):
        result = run(complete_rows() + [row("U1", category="기타")])
        self.assertEqual(result["parts"]["학점"]["status"], "확인 필요")
        self.assertEqual(result["parts"]["학점"]["unknown_credits"], 3)
        self.assertEqual(diagnose_credits(courses(row("X1")), 2023)["status"], "판단 불가")


class RequiredCourseTest(unittest.TestCase):
    def status(self, frame, code, replacements=()):
        return diagnose_required(frame, 2022, replacements)["table"].set_index("코드").loc[code, "상태"]

    def test_code_is_required_for_a_match(self):
        self.assertEqual(self.status(courses(row("DS101", "기초통계")), "DS101"), "이수 완료")
        self.assertEqual(self.status(courses(row("", "기초통계")), "DS101"), "확인 필요")
        self.assertEqual(self.status(courses(row("DS101X", "기초통계개론")), "DS101"), "미이수")
        self.assertEqual(self.status(courses(row("DS101", grade="", current="Y")), "DS101"), "수강 중")

    def test_replacement_needs_full_approval(self):
        frame = courses(row("R1", category="교양선택", credits=2))
        item = {"original_code": "GE201", "replacement_code": "R1", "approved": True, "evidence": "승인 문서",
                "credits": 3, "category": "liberal_area"}
        self.assertEqual(self.status(frame, "GE201", [item]), "특별대체")
        self.assertEqual(credit_totals(apply_replacements(frame, [item]))[0]["liberal_area"], 3)
        for change, expected in (({"approved": False}, "미이수"), ({"evidence": ""}, "확인 필요"), ({"credits": None}, "확인 필요"),
                                 ({"category": ""}, "확인 필요"), ({"replacement_code": "R9"}, "미이수")):
            with self.subTest(change=change):
                self.assertEqual(self.status(frame, "GE201", [{**item, **change}]), expected)
                self.assertEqual(credit_totals(apply_replacements(frame, [{**item, **change}]))[0]["liberal_elective"], 2)


class OtherRequirementTest(unittest.TestCase):
    def test_core_areas(self):
        def core(*areas, last=None):
            rows = [row(f"C{i}", category="교양영역", area=area) for i, area in enumerate(areas)]
            if last:
                rows[-1] = row("C9", category="교양영역", area=areas[-1], **last)
            return diagnose_core(courses(*rows), 2022)["status"]
        self.assertEqual(core("언어와문화", "사회탐구", "자연탐구"), "충족")
        self.assertEqual(core("언어와문화", "사회탐구", "자연탐구", last={"grade": "", "current": "Y"}), "이수 예정")
        self.assertEqual(core("언어와문화", "사회탐구", "사회탐구"), "부족")
        self.assertEqual(core("건강과생활", "사회탐구", "자연탐구"), "부족")
        self.assertEqual(core("언어와문화", "사회탐구", "디지털"), "부족")

    def test_certification_total_alone_is_not_enough(self):
        full = COMPLETE["certification"]
        self.assertEqual(diagnose_certification(2022, **full)["status"], "충족")
        self.assertEqual(diagnose_certification(2022, scores=full["scores"], activities={"진로상담": True})["status"], "확인 필요")
        self.assertEqual(diagnose_certification(2022, total=95, activities=full["activities"])["status"], "확인 필요")
        self.assertEqual(diagnose_certification(2022, scores={"인성": 10, "창의": 50, "국제": 20}, activities=full["activities"])["status"], "부족")
        self.assertEqual(diagnose_certification(2023, total=75)["status"], "확인 필요")
        self.assertEqual(diagnose_certification(2010)["status"], "판단 불가")

    def test_service_needs_every_step(self):
        self.assertEqual(diagnose_service(100, {"사전교육": True})["status"], "부족")

    def test_competency_needs_official_confirmation(self):
        frame = courses(*[row(f"M{i}", grade=g) for i, g in enumerate(["A+", "A0", "B+", "B0", "B"])])
        result = diagnose_competency(frame, claims=[{"item": "thesis", "evidence": "확인서"}, {"item": "project", "evidence": ""}])
        self.assertEqual((result["score"], result["status"]), (160, "확인 필요"))


class IntegratedTest(unittest.TestCase):
    def test_final_result(self):
        self.assertEqual(run(complete_rows())["final"], "충족")
        self.assertEqual(run(complete_rows(), competency=None)["final"], "확인 필요")
        self.assertEqual(run(complete_rows(), activity_count=0)["final"], "부족")
        self.assertEqual(run(complete_rows()[1:] + [row("FX", category="전공기초")])["parts"]["필수과목"]["status"], "부족")
        planned = complete_rows()
        planned[0] = row("DS101", "기초통계", "전공기초", grade="", current="Y")
        self.assertEqual(run(planned)["final"], "이수 예정")

    def test_other_cohort_never_uses_2022_rules(self):
        result = run(complete_rows(), year=2023, certification={"total": 100})
        self.assertEqual(result["final"], "확인 필요")
        self.assertEqual({result["parts"][name]["status"] for name in ("학점", "필수과목", "중핵교양")}, {"판단 불가"})


if __name__ == "__main__":
    unittest.main()
