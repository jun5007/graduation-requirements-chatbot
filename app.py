from pathlib import Path

import pandas as pd
import streamlit as st

from gradbot.chat import DocumentIndex, answer
from gradbot.rules import NOTICE, RULES, certification_rule, diagnose, read_course_file

st.set_page_config(page_title="졸업요건 챗봇", page_icon="🎓")
st.title("졸업요건 챗봇")
st.warning(NOTICE)

with st.sidebar:
    year = st.selectbox("입학 학번", range(2019, 2027), index=3, format_func=lambda value: f"{value}학번")
    upload = st.file_uploader("이수과목 파일(CSV, XLSX)", type=["csv", "xlsx"])
    st.caption("파일이 없으면 가상 학생 V001의 예시를 사용합니다. 올린 파일은 디스크에 저장하지 않습니다.")
    student_id = st.text_input("파일 안의 학번(여러 명일 때)")

try:
    courses = read_course_file(upload.getvalue(), upload.name) if upload else pd.read_csv(
        Path(__file__).parent / "data" / "courses_sample.csv", dtype=str, keep_default_na=False)
except Exception as error:  # 손상된 파일도 화면 오류로 안내한다.
    st.error(f"파일을 읽지 못했습니다: {error}")
    st.stop()

chat_tab, diagnosis_tab = st.tabs(["질의응답", "통합 진단"])

with chat_tab:
    question = st.text_input("질문", "2022학번 졸업학점과 중핵교양 기준은?")
    if question:
        try:
            result = answer(question, DocumentIndex(RULES["documents"]), year=year, courses=courses, student_id=student_id)
        except ValueError as error:
            st.error(str(error))
        else:
            st.markdown(result["text"])
            for hit in result["hits"]:
                with st.expander(f"검색된 문서: {hit['title']} (유사도 {hit['score']:.2f})"):
                    st.write(hit["text"])
                    st.caption(f"출처: {hit['source']}")

with diagnosis_tab:
    rule = certification_rule(year)
    with st.form("diagnosis"):
        scores = {area: st.number_input(f"졸업인증 {area} 점수(기준 {needed})", 0, 200, 0)
                  for area, needed in rule["areas"].items()}
        total = None if rule["areas"] else st.number_input(f"졸업인증 총점(기준 {rule['total']})", 0, 200, 0)
        activities = {name: st.checkbox(f"{name} 완료") for name in rule["activities"]}
        hours = st.number_input("봉사시간", 0, 1000, 0)
        steps = {name: st.checkbox(f"{name} 완료") for name in RULES["service"]["steps"]}
        count = st.number_input("학과활동 횟수", 0, 100, 0)
        submitted = st.form_submit_button("진단하기")
    if submitted:
        try:
            result = diagnose(courses, year, student_id=student_id, service_hours=hours, service_steps=steps,
                              activity_count=count,
                              certification={"scores": scores, "total": total, "activities": activities})
        except ValueError as error:
            st.error(str(error))
        else:
            st.subheader(f"결과: {result['final']}")
            st.table(pd.DataFrame([{"요건": name, "상태": part["status"], "남은 것": ", ".join(part.get("needs", []))}
                                   for name, part in result["parts"].items()]).set_index("요건"))
            for name in ("학점", "필수과목"):
                if result["parts"][name]["table"] is not None:
                    st.write(f"**{name} 상세**")
                    st.dataframe(result["parts"][name]["table"], hide_index=True)
            if result["parts"]["학점"]["unknown_credits"]:
                st.info(f"이수구분을 알 수 없는 {result['parts']['학점']['unknown_credits']:g}학점은 합계에서 뺐습니다.")
