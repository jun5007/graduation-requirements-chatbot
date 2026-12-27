"""가상 규정으로 계산 정확도, 답변 정확도, 문서 검색 품질을 잰다. 외부 통신은 없다."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sklearn.feature_extraction.text import TfidfVectorizer

from gradbot.chat import DocumentIndex, answer, parse_cohorts
from gradbot.rules import RULES, diagnose_core, diagnose_credits, diagnose_required, normalize_courses, read_course_file

CASES = json.loads((ROOT / "evaluation" / "cases.json").read_text(encoding="utf-8"))
HOLDOUT = json.loads((ROOT / "evaluation" / "holdout.json").read_text(encoding="utf-8"))


def word_baseline():
    """비교 기준: 띄어쓰기 단위 TF-IDF. 문서 거르기와 순위 규칙은 챗봇과 같다."""
    index = DocumentIndex(RULES["documents"])
    index.vectorizer = TfidfVectorizer()
    index.matrix = index.vectorizer.fit_transform([row["title"] + " " + row["text"] for row in index.rows])
    return index


def diagnose(case):
    frame = read_course_file((ROOT / "data" / "courses_sample.csv").read_bytes(), "courses_sample.csv")
    for code, values in case["edits"].items():
        for column, value in values.items():
            frame.loc[frame["교과목코드"] == code, column] = value
    for extra in case["add"]:
        row = frame[frame["교과목코드"] == extra["copy"]].iloc[0].to_dict()
        frame.loc[len(frame)] = row | {key: value for key, value in extra.items() if key != "copy"}
    courses = normalize_courses(frame)
    credits = diagnose_credits(courses, 2022)["table"].set_index("구분")
    required = diagnose_required(courses, 2022)["table"]["상태"]
    return credits["취득"].to_dict() | {
        "전체 부족": credits.loc["전체학점", "부족"],
        "미이수 필수": int((required == "미이수").sum()),
        "수강 중 필수": int((required == "수강 중").sum()),
        "중핵 남은 조건": diagnose_core(courses, 2022)["needs"],
    }


def evaluate(cases=CASES, index=None):
    failures, checks = [], 0
    for case in cases.get("diagnosis", []):
        actual = diagnose(case)
        for key, expected in case["expected"].items():
            checks += 1
            if actual[key] != expected:
                failures.append(f"계산 / {case['name']} / {key}: 정답 {expected}, 결과 {actual[key]}")
    index = index or DocumentIndex(RULES["documents"])
    wrong = [case for case in cases["answers"] if case["contains"] not in answer(case["question"], index)["text"]]
    failures += [f"답변 / {case['question']} / 기대한 내용: {case['contains']}" for case in wrong]
    ranks = []
    for case in cases["retrieval"]:
        hits = [hit["id"] for hit in index.search(case["question"], parse_cohorts(case["question"])[0])]
        ranks.append(hits.index(case["relevant"]) + 1 if case["relevant"] in hits else 0)
        if ranks[-1] != 1:
            failures.append(f"검색 / {case['question']} / 정답 {case['relevant']}, 결과 {hits}")
    total = len(ranks)
    return {
        "계산 정확도": (checks - sum(item.startswith("계산") for item in failures), checks),
        "답변 정확도": (len(cases["answers"]) - len(wrong), len(cases["answers"])),
        "검색 1순위 적중": (ranks.count(1), total),
        "검색 3순위 안 적중": (sum(rank > 0 for rank in ranks), total),
        "MRR": round(sum(1 / rank for rank in ranks if rank) / total, 3),
    }, failures


if __name__ == "__main__":
    for title, cases, index in (("개발 문항", CASES, None), ("홀드아웃 문항", HOLDOUT, None),
                                ("홀드아웃 문항, 단어 TF-IDF 기준선(검색만 비교)", HOLDOUT, word_baseline())):
        scores, failures = evaluate(cases, index)
        print(f"\n[{title}]")
        for name, value in scores.items():
            if isinstance(value, tuple) and value[1]:
                print(f"{name}: {value[0]}/{value[1]} ({value[0] / value[1]:.1%})")
            elif not isinstance(value, tuple):
                print(f"{name}: {value}")
        print("틀린 문항")
        print("\n".join(f"- {item}" for item in failures) or "- 없음")
