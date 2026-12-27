"""졸업요건 진단. 학점과 상태는 모두 data/rules.json의 규칙으로 계산한다."""
import io
import math
import json
import re
from pathlib import Path

import pandas as pd

RULES = json.loads((Path(__file__).resolve().parents[1] / "data" / "rules.json").read_text(encoding="utf-8"))
NOTICE = RULES["notice"]

LABELS = {
    "liberal_common": "교양공통", "liberal_area": "교양영역", "liberal_elective": "교양선택",
    "major_foundation": "전공기초", "major_elective": "전공선택",
    "liberal_total": "교양합계", "major_total": "전공합계", "total": "전체학점",
}
CATEGORIES = {LABELS[key]: key for key in list(LABELS)[:5]} | {"중핵교양": "liberal_area"}
ALIASES = {
    "student_id": ["학번", "student_id"], "code": ["교과목코드", "과목코드", "코드"],
    "name": ["교과목명", "과목명", "강좌명"], "category": ["이수구분", "교과구분"],
    "credits": ["학점", "취득학점"], "grade": ["성적", "등급"], "core_area": ["중핵교양영역", "중핵영역"],
    "semester": ["이수학기", "학기"], "status": ["이수상태", "상태"], "in_progress": ["수강중", "수강중여부"],
}
REQUIRED_COLUMNS = {"code", "name", "category", "credits"}
FAIL_GRADES = {"F", "F0", "NP", "N", "U", "W", "FAIL", "불합격", "미이수", "수강포기"}
PASS_GRADES = {"A+", "A0", "A", "B+", "B0", "B", "C+", "C0", "C", "D+", "D0", "D", "P", "PASS", "S"}
B_OR_BETTER = {"A+", "A0", "A", "B+", "B0", "B"}


def clean(value):
    return "" if pd.isna(value) else re.sub(r"\s+", " ", str(value)).strip()


def rule_for(section, year):
    return RULES[section].get(str(year))


def certification_rule(year):
    return next((rule for rule in RULES["certification"] if year in rule["years"]), None)


def read_course_file(data, filename):
    suffix = Path(filename).suffix.lower()
    # 빈칸이 "nan"이라는 과목코드로 바뀌지 않도록 모두 문자열로 읽는다.
    options = {"dtype": str, "keep_default_na": False}
    if suffix == ".xlsx":
        return pd.read_excel(io.BytesIO(data), **options)
    if suffix != ".csv":
        raise ValueError("CSV 또는 XLSX 파일만 지원합니다.")
    for encoding in ("utf-8-sig", "cp949"):
        try:
            return pd.read_csv(io.BytesIO(data), encoding=encoding, **options)
        except UnicodeDecodeError:
            continue
    raise ValueError("CSV 인코딩을 확인해 주세요(UTF-8 또는 CP949).")


def _state(row):
    grade, status = row["grade"].upper(), row["status"].replace(" ", "")
    if grade in FAIL_GRADES or any(word in status for word in ("미이수", "미수강", "수강포기", "수강취소", "불합격")):
        return "excluded"
    if row["in_progress"].lower() in {"1", "true", "y", "yes", "예", "o", "수강중"} or "수강중" in status:
        return "in_progress"
    if grade in PASS_GRADES and "미확" not in status:
        return "completed"
    return "unconfirmed"


def normalize_courses(frame):
    normalized_headers = [clean(column).replace(" ", "") for column in frame.columns]
    if len(set(normalized_headers)) != len(normalized_headers):
        raise ValueError("중복된 열 이름이 있습니다.")
    by_name = dict(zip(normalized_headers, frame.columns))
    out = pd.DataFrame(index=frame.index)
    for key, aliases in ALIASES.items():
        matches = [by_name[alias] for alias in aliases if alias in by_name]
        if len(matches) > 1:
            raise ValueError(f"같은 의미의 열이 중복되었습니다: {aliases[0]}")
        column = matches[0] if matches else None
        if column is None and key in REQUIRED_COLUMNS:
            raise ValueError(f"필수 열이 없습니다: {aliases[0]}")
        out[key] = frame[column].map(clean) if column is not None else ""
    if ((out["code"] == "") & (out["name"] == "")).any():
        raise ValueError("과목코드 또는 과목명이 필요합니다.")
    out["credits"] = pd.to_numeric(out["credits"], errors="coerce")
    if not out["credits"].between(0, 30).all():
        raise ValueError("학점은 0~30 사이의 숫자여야 합니다.")
    out["state"] = [_state(row) for row in out.to_dict("records")]
    out["course_key"] = out["code"].where(out["code"] != "", "이름:" + out["name"])
    out["category_key"] = [CATEGORIES.get(value.replace(" ", "")) for value in out["category"]]
    return out


def select_student(courses, student_id=""):
    ids = sorted(set(courses["student_id"]) - {""})
    student_id = clean(student_id)
    if ids and (courses["student_id"] == "").any():
        raise ValueError("학번이 있는 기록과 없는 기록이 섞여 있습니다.")
    if not student_id and len(ids) > 1:
        raise ValueError(f"학생 {len(ids)}명의 기록이 섞여 있습니다. 학번을 지정해 주세요.")
    if student_id and ids:
        if student_id not in ids:
            raise ValueError("지정한 학번의 이수내역이 없습니다.")
        return courses[courses["student_id"] == student_id].copy()
    return courses.copy()


def split_courses(courses):
    """재수강과 중복을 한 번만 세도록 완료·수강 중 과목을 나눈다."""
    ordered = courses.sort_values("semester", kind="stable")
    done = ordered[ordered["state"] == "completed"].drop_duplicates("course_key", keep="last")
    current = ordered[ordered["state"] == "in_progress"].drop_duplicates("course_key", keep="last")
    return done, current[~current["course_key"].isin(done["course_key"])]


def credit_totals(frame):
    known = frame[frame["category_key"].notna()]
    totals = {key: float(known.loc[known["category_key"] == key, "credits"].sum()) for key in list(LABELS)[:5]}
    totals["liberal_total"] = sum(value for key, value in totals.items() if key.startswith("liberal_"))
    totals["major_total"] = totals["major_foundation"] + totals["major_elective"]
    totals["total"] = totals["liberal_total"] + totals["major_total"]
    return totals, float(frame["credits"].sum() - known["credits"].sum())


def diagnose_credits(courses, year):
    rule = rule_for("credits", year)
    if rule is None:
        return {"status": "판단 불가", "table": None, "unknown_credits": 0.0}
    done, current = split_courses(courses)
    (got, unknown_done), (doing, unknown_current) = credit_totals(done), credit_totals(current)
    rows = []
    for key, needed in rule.items():
        status = "충족" if got[key] >= needed else "수강 중" if got[key] + doing[key] >= needed else "부족"
        rows.append({"구분": LABELS[key], "필요": needed, "취득": got[key], "수강 중": doing[key],
                     "부족": max(0.0, needed - got[key]), "상태": status})
    states = {row["상태"] for row in rows}
    status = "부족" if "부족" in states else "이수 예정" if "수강 중" in states else "충족"
    unknown = unknown_done + unknown_current
    if unknown and status != "부족":
        status = "확인 필요"
    return {"status": status, "table": pd.DataFrame(rows), "unknown_credits": unknown}


def replacement_status(item, done_codes):
    """특별대체는 승인, 증빙, 인정학점, 이수구분, 실제 이수가 모두 확인될 때만 인정한다."""
    if item.get("approved") is not True:
        return "미승인"
    credits = item.get("credits")
    if not item.get("evidence") or item.get("category") not in list(LABELS)[:5] \
            or isinstance(credits, bool) or not isinstance(credits, (int, float)) \
            or not math.isfinite(credits) or not 0 < credits <= 30:
        return "확인 필요"
    return "승인" if item.get("replacement_code") in done_codes else "대체과목 미이수"


def apply_replacements(courses, replacements):
    out = courses.copy()
    done_codes = set(split_courses(out)[0]["code"])
    for item in replacements:
        if replacement_status(item, done_codes) == "승인":
            rows = out["code"] == item["replacement_code"]
            out.loc[rows, "category_key"] = item["category"]
            out.loc[rows, "credits"] = item["credits"]
    return out


def diagnose_required(courses, year, replacements=()):
    required = rule_for("required_courses", year)
    if required is None:
        return {"status": "판단 불가", "table": None}
    done, current = split_courses(courses)
    pending = courses[courses["state"] == "unconfirmed"]
    done_codes = set(done["code"])
    rows = []
    for course in required:
        code, note = course["code"], ""
        swaps = {replacement_status(item, done_codes) for item in replacements if item.get("original_code") == code}
        if code in done_codes:
            status = "이수 완료"
        elif code in set(current["code"]):
            status = "수강 중"
        elif "승인" in swaps:
            status = "특별대체"
        elif "확인 필요" in swaps:
            status, note = "확인 필요", "대체 인정 정보 부족"
        elif code in set(pending["code"]):
            status, note = "확인 필요", "성적 미확인"
        elif course["name"] in set(done["name"]):
            status, note = "확인 필요", "과목명만 일치"
        else:
            status = "미이수"
        rows.append({"코드": code, "과목": course["name"], "상태": status, "비고": note})
    states = {row["상태"] for row in rows}
    status = "부족" if "미이수" in states else "확인 필요" if "확인 필요" in states \
        else "이수 예정" if "수강 중" in states else "충족"
    return {"status": status, "table": pd.DataFrame(rows)}


def diagnose_core(courses, year):
    rule = rule_for("core", year)
    if rule is None:
        return {"status": "판단 불가", "needs": []}
    allowed = set(RULES["core_areas"]) - {rule["forbidden_area"]}
    done, current = (part[part["core_area"].isin(allowed)] for part in split_courses(courses))

    def missing(part):
        areas, credits = set(part["core_area"]), part["credits"].sum()
        needs = [] if rule["required_area"] in areas else [f"{rule['required_area']} 영역"]
        if len(areas) < rule["distinct_areas"]:
            needs.append(f"서로 다른 영역 {rule['distinct_areas'] - len(areas)}개")
        if credits < rule["credits"]:
            needs.append(f"{rule['credits'] - credits:g}학점")
        return needs

    now, planned = missing(done), missing(pd.concat([done, current]))
    return {"status": "충족" if not now else "이수 예정" if not planned else "부족", "needs": now}


def diagnose_certification(year, scores=None, total=None, activities=None):
    rule = certification_rule(year)
    if rule is None:
        return {"status": "판단 불가", "needs": []}
    scores, activities = scores or {}, activities or {}
    needs = [f"{area} {needed - scores[area]:g}점" for area, needed in rule["areas"].items()
             if area in scores and scores[area] < needed]
    unknown = [area for area in rule["areas"] if area not in scores]
    if rule["areas"] and not unknown:
        total = sum(scores[area] for area in rule["areas"])
    if total is not None and total < rule["total"]:
        needs.append(f"총점 {rule['total'] - total:g}점")
    needs += [f"{name} 활동" for name in rule["activities"] if activities.get(name) is False]
    unknown += [name for name in rule["activities"] if name not in activities]
    # 활동 목록이 등록되지 않은 학번은 총점만으로 충족이라고 하지 않는다.
    confirmed = total is not None and not unknown and bool(rule["activities"])
    return {"status": "부족" if needs else "충족" if confirmed else "확인 필요", "needs": needs}


def diagnose_service(hours, steps):
    rule = RULES["service"]
    needs = [f"{rule['hours'] - hours:g}시간"] if hours < rule["hours"] else []
    needs += [name for name in rule["steps"] if not steps.get(name)]
    return {"status": "부족" if needs else "충족", "needs": needs}


def diagnose_competency(courses, claims=(), applies=None, certified=None):
    """점수표는 예상치다. 적용 대상과 공식 인증 여부를 모르면 충족으로 판정하지 않는다."""
    points = RULES["competency"]["points"]
    done, _ = split_courses(courses)
    majors = done[done["category_key"].isin(["major_foundation", "major_elective"])]
    verified = {claim["item"] for claim in claims if claim.get("item") in points and claim.get("evidence")}
    if majors["grade"].str.upper().isin(B_OR_BETTER).sum() >= 5:
        verified.add("major_b5")
    status = "비적용" if applies is False else "확인 필요" if applies is None or certified is None \
        else "충족" if certified else "부족"
    return {"status": status, "score": sum(points[item] for item in verified), "needs": []}


def diagnose(courses, year, *, student_id="", replacements=(), certification=None, service_hours=0,
             service_steps=None, activity_count=0, competency=None):
    courses = apply_replacements(select_student(normalize_courses(courses), student_id), replacements)
    limit = RULES["department_activity"]
    parts = {
        "학점": diagnose_credits(courses, year),
        "필수과목": diagnose_required(courses, year, replacements),
        "중핵교양": diagnose_core(courses, year),
        "졸업인증": diagnose_certification(year, **(certification or {})),
        "봉사학습": diagnose_service(service_hours, service_steps or {}),
        "학과활동": {"status": "충족" if activity_count >= limit else "부족",
                 "needs": [] if activity_count >= limit else [f"{limit - activity_count}회"]},
        "전공역량": diagnose_competency(courses, **(competency or {})),
    }
    states = {part["status"] for part in parts.values()}
    if "부족" in states:
        final = "부족"
    elif states & {"확인 필요", "판단 불가"}:
        final = "확인 필요"
    else:
        final = "이수 예정" if "이수 예정" in states else "충족"
    return {"final": final, "parts": parts}
