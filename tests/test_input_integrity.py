import unittest
import pandas as pd
from gradbot.rules import normalize_courses, select_student, replacement_status

def frame(**changes):
    return pd.DataFrame([{"학번":"DEMO","교과목코드":"X","교과목명":"가상 과목",
                          "이수구분":"전공선택","학점":"3","성적":"A",**changes}])

class InputIntegrityTests(unittest.TestCase):
    def test_rejects_ambiguous_columns(self):
        for data in (frame(취득학점="6"), frame(**{" 학점 ":"6"})):
            with self.subTest(columns=list(data.columns)), self.assertRaises(ValueError):
                normalize_courses(data)

    def test_missing_identity_rejected(self):
        with self.assertRaises(ValueError):
            normalize_courses(frame(교과목코드="", 교과목명=""))

    def test_mixed_identified_and_unidentified_students_rejected(self):
        data = normalize_courses(pd.concat([frame(),frame(학번="",교과목코드="Y")],ignore_index=True))
        for student_id in ("","DEMO"):
            with self.subTest(student_id=student_id), self.assertRaises(ValueError):
                select_student(data,student_id)

    def test_anonymous_single_student_is_supported(self):
        data = normalize_courses(frame(학번=""))
        self.assertEqual(len(select_student(data)),1)

    def test_approval_must_be_explicit_and_credits_finite(self):
        item = {"approved":True,"evidence":"가상 증빙","category":"major_elective",
                "credits":3,"replacement_code":"X"}
        self.assertEqual(replacement_status(item,{"X"}),"승인")
        for change in ({"approved":"false"},{"credits":True},{"credits":float("inf")},{"credits":31}):
            self.assertNotEqual(replacement_status({**item,**change},{"X"}),"승인")
