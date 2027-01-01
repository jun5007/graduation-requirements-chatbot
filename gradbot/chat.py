"""문서 검색과 답변. 답변 문장은 규칙으로 만들고 검색 결과는 근거로 붙인다."""
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .rules import (LABELS, NOTICE, RULES, certification_rule, clean, diagnose_required, normalize_courses,
                    rule_for, select_student)

COHORT = re.compile(r"(?<!\d)(?:(20\d{2})\d{4}(?!\d)|((?:20)?\d{2})\s*학번)")
NEGATION = re.compile(r"\s*(?:은|는|이|가)?\s*(?:말고|제외|빼고|아니고|아니라|아닌(?!가))")
UNRELATED = "졸업요건과 관련 없는 질문입니다."
DOMAIN_WORDS = ("졸업", "학점", "전공", "교양", "중핵", "인증", "봉사", "학번", "과목", "학년", "학기", "필수", "역량")
OVERVIEW = re.compile(r"졸업(?:요건|조건|기준|하려면|하려고|에필요)")
ACTIVITIES = {"경진대회": "contest", "인턴": "internship", "오픈소스": "opensource", "논문": "thesis", "프로젝트": "project"}


def parse_cohorts(question):
    """질문의 학번을 (대상, 제외)로 나눈다. '2026년 공지' 같은 연도는 학번으로 보지 않는다."""
    targets, excluded = [], []
    for match in COHORT.finditer(question):
        year = int(match[1] or match[2])
        year += 2000 if year < 100 else 0
        bucket = excluded if NEGATION.match(question, match.end()) else targets
        if year not in bucket:
            bucket.append(year)
    return [year for year in targets if year not in excluded], excluded


class DocumentIndex:
    """승인된 문서만 문자 n-gram TF-IDF로 검색한다."""

    def __init__(self, documents):
        self.documents = {document["id"]: dict(document) for document in documents}
        self._rebuild()

    def _rebuild(self):
        self.rows = [document for document in self.documents.values() if document["approved"]]
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5))
        self.matrix = (self.vectorizer.fit_transform([row["title"] + " " + row["text"] for row in self.rows])
                       if self.rows else None)

    def approve(self, document_id):
        self.documents[document_id]["approved"] = True
        self._rebuild()

    def search(self, question, years=(), limit=3, threshold=0.03):
        if self.matrix is None or not question.strip() or limit <= 0:
            return []
        # 학번은 아래에서 문서를 거르는 데 쓴다. 학번과 학년의 숫자가 본문의 다른 숫자와 겹쳐 점수를 올리지 않게 뺀다.
        words = re.sub(r"\d+(?=\s*학년)", " ", COHORT.sub(" ", question))
        scores = cosine_similarity(self.vectorizer.transform([words]), self.matrix)[0]
        if scores.max() < threshold:  # "22학번"처럼 숫자를 빼면 찾을 말이 없는 질문
            scores = cosine_similarity(self.vectorizer.transform([question]), self.matrix)[0]
        hits = [{**row, "score": float(score)} for row, score in zip(self.rows, scores)
                if score >= threshold and (not years or not row["years"] or set(years) & set(row["years"]))]
        return sorted(hits, key=lambda hit: hit["score"], reverse=True)[:limit]


def _course_line(course):
    year = f"권장 {course['recommended_year']}학년" if course["recommended_year"] else "권장 학년 확인 불가"
    return f"- {course['code']} {course['name']} / {course['credits']}학점 / {LABELS[course['category']]} / {year}"


def _credit_answer(year):
    rule = rule_for("credits", year)
    if rule is None:
        return f"{year}학번의 학점 기준은 등록된 자료가 없어 판단 불가입니다."
    gap = rule["total"] - rule["major_total"] - rule["liberal_total"]
    return (f"{year}학번은 총 {rule['total']}학점, 교양 {rule['liberal_total']}학점, 전공 {rule['major_total']}학점입니다. "
            f"교양과 전공 최소합계 외에 {gap}학점이 더 필요합니다.")


def _core_answer(year):
    rule = rule_for("core", year)
    if rule is None:
        return f"{year}학번의 중핵교양 기준은 등록된 자료가 없어 판단 불가입니다."
    return (f"{year}학번 중핵교양은 서로 다른 {rule['distinct_areas']}개 영역 {rule['credits']}학점이며 "
            f"{rule['required_area']} 영역을 포함해야 합니다. {rule['forbidden_area']} 영역은 인정되지 않습니다.")


def _certification_answer(year):
    rule = certification_rule(year)
    if rule is None:
        return f"{year}학번의 졸업인증 기준은 등록된 자료가 없어 판단 불가입니다."
    text = f"{year}학번 졸업인증 총점은 {rule['total']}점입니다."
    if rule["areas"]:
        text += f" 영역별로 {', '.join(f'{area} {points}점' for area, points in rule['areas'].items())}을 채워야 합니다."
    if rule["activities"]:
        text += f" {', '.join(rule['activities'])} 활동도 모두 완료해야 합니다."
    return text


def _required_answer(year, compact):
    courses = rule_for("required_courses", year)
    if courses is None:
        return f"{year}학번의 필수과목은 등록된 자료가 없어 판단 불가입니다."
    wanted = [prefix for word, prefix in (("전공", "major_"), ("교양", "liberal_")) if word in compact] or ["major_", "liberal_"]
    lines = [_course_line(course) for course in courses if course["category"].startswith(tuple(wanted))]
    return f"{year}학번 필수과목입니다.\n" + "\n".join(lines)


def _missing_answer(year, courses, student_id):
    if courses is None:
        return "이수과목 파일을 올리면 미이수 필수과목을 계산할 수 있습니다."
    result = diagnose_required(select_student(normalize_courses(courses), student_id), year)
    if result["table"] is None:
        return f"{year}학번의 필수과목은 등록된 자료가 없어 판단 불가입니다."
    rows = result["table"][~result["table"]["상태"].isin(["이수 완료", "특별대체"])]
    return "입력한 이수내역 기준으로 남은 필수과목입니다.\n" + (
        "\n".join(f"- {row['코드']} {row['과목']}: {row['상태']}" for row in rows.to_dict("records")) or "- 없음")


def answer(question, index, *, year=None, courses=None, student_id=""):
    question = clean(question)
    compact = question.replace(" ", "")
    all_courses = [course for group in RULES["required_courses"].values() for course in group]
    named = [course for course in all_courses if course["name"] in compact or course["code"] in compact.upper()]
    activities = [word for word in ACTIVITIES if word in compact and re.search(r"점수|몇점", compact) and not named]
    if not named and not activities and not any(word in question for word in DOMAIN_WORDS):
        return {"text": UNRELATED, "hits": []}
    targets, excluded = parse_cohorts(question)
    years = targets or ([year] if year and year not in excluded else [])

    topics = []
    if named:
        topics.append(lambda _: "\n".join(map(_course_line, named)) + "\n실제 개설 학기는 등록된 자료가 없어 확인이 필요합니다.")
    elif re.search(r"(?:안들은|미이수|못들은|이수하지못한|남은).*필수", compact):
        topics.append(lambda y: _missing_answer(y, courses, student_id))
    elif "필수" in compact:
        topics.append(lambda y: _required_answer(y, compact))
    if "학점" in compact and not named:
        topics.append(_credit_answer)
    if "중핵" in compact:
        topics.append(_core_answer)
    if "인증" in compact:
        topics.append(_certification_answer)
    overview = not (topics or activities or "봉사" in compact or "역량" in compact) and bool(OVERVIEW.search(compact))
    if overview:
        topics = [_credit_answer, lambda y: _required_answer(y, compact), _core_answer, _certification_answer]

    parts = []
    if topics and not years and not named:
        parts.append("기준이 학번마다 다릅니다. 입학 학번을 알려 주세요.")
    elif named:
        parts.append(topics[0](None))
        parts += [topic(y) for topic in topics[1:] for y in years]
    else:
        parts += [topic(y) for topic in topics for y in years]
    if overview or "봉사" in compact:
        rule = RULES["service"]
        parts.append(f"봉사학습은 총 {rule['hours']}시간이며 {', '.join(rule['steps'])}이(가) 필요합니다.")
    if overview:
        parts.append(f"학과활동은 {RULES['department_activity']}회 필요합니다.")
    if activities:
        points = RULES["competency"]["points"]
        parts.append(f"전공역량 점수는 {', '.join(f'{word} {points[ACTIVITIES[word]]}점' for word in activities)}입니다. "
                     "수상 여부나 참여 기간 같은 세부 인정 조건은 등록된 자료가 없어 확인이 필요합니다.")
    if overview or "역량" in compact:
        parts.append(f"전공역량은 {RULES['competency']['total']}점 이상입니다. 적용 학번은 학과 확인이 필요합니다.")
    text = "\n\n".join(parts) or "등록된 규칙으로 답을 만들 수 없습니다. 아래 검색된 문서를 확인해 주세요."
    return {"text": text, "hits": index.search(question, years), "notice": NOTICE}
