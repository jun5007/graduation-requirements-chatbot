import unittest

from streamlit.testing.v1 import AppTest

from gradbot.rules import NOTICE


class AppScreenTest(unittest.TestCase):
    def test_chat_and_diagnosis(self):
        app = AppTest.from_file("../app.py").run(timeout=30)
        self.assertFalse(app.exception)
        self.assertEqual(app.warning[0].value, NOTICE)
        self.assertTrue(any("126학점" in block.value for block in app.markdown))
        app.button[0].click().run(timeout=30)
        self.assertFalse(app.exception)
        self.assertEqual(app.subheader[0].value, "결과: 부족")

    def test_every_cohort_renders(self):
        app = AppTest.from_file("../app.py").run(timeout=30)
        for year in (2019, 2023, 2026):
            app.sidebar.selectbox[0].set_value(year).run(timeout=30)
            app.button[0].click().run(timeout=30)
            self.assertFalse(app.exception)
            self.assertFalse(app.error)


if __name__ == "__main__":
    unittest.main()
