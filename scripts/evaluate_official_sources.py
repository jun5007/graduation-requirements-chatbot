"""Read-only retrieval pilot using small factual summaries from public SCH pages.

Not the authoritative graduation-rule database. No personal records, network,
or LLM needed; questions and relevance labels are AI-authored.
"""
import json
import sys
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gradbot.chat import DocumentIndex

CURRICULUM = "https://home.sch.ac.kr/aibigdata/02/0101.jsp"
CERTIFICATION = "https://inno.sch.ac.kr/pages/65d5921e9deeed883e0c97e4"
INTRO = "https://home.sch.ac.kr/aibigdata/01/0101.jsp"
# Facts selected from the displayed curriculum (not a complete reproduction).
DOCS = [
    ("curr-1", "1학년 교육과정", "미적분학과 확률과통계, 오픈소스SW활용, R프로그래밍, 데이터과학입문 및 파이썬프로그래밍이 목록에 있다.", CURRICULUM),
    ("curr-2", "2학년 교육과정", "자료구조, 선형대수학, 데이터마이닝, 데이터베이스, 머신러닝, 딥러닝기초와 데이터시각화가 목록에 있다.", CURRICULUM),
    ("curr-3", "3학년 교육과정", "시계열분석, 하둡, 자연어처리, 비정형데이터분석, 알고리즘, 설명가능한인공지능, 캡스톤디자인1이 목록에 있다.", CURRICULUM),
    ("curr-4", "4학년 교육과정", "산학캡스톤디자인, 졸업종합지도, 컴퓨터비전과패턴인식, AI윤리와보안, 고급딥러닝 및 현장실습이 목록에 있다.", CURRICULUM),
    ("cert", "다면적졸업인증제", "2016년 입학생부터 교과 수업과 별개로 비교과 참여를 통한 인증점수가 졸업 조건에 포함되는 제도다. 대학 공통기준, 비교과 배점표를 안내한다.", CERTIFICATION),
    ("intro", "학과 교육 방향", "수학·통계·컴퓨터과학 기초 및 AI와 데이터 기술을 교육하며 금융, 의료, 모빌리티, 제조 등 응용 실습을 다룬다.", INTRO),
]
CASES = [
    ("오픈소스SW활용은 몇 학년 교육과정에 있어?", "curr-1"),
    ("R 프로그래밍을 배우는 학년은?", "curr-1"),
    ("자료구조와 데이터베이스를 배우는 학년은?", "curr-2"),
    ("머신러닝과 딥러닝기초가 있는 교육과정", "curr-2"),
    ("시계열 분석과 자연어 처리는 어느 학년?", "curr-3"),
    ("하둡과 설명가능한 인공지능 과목 정보", "curr-3"),
    ("졸업종합지도와 산학캡스톤디자인은 몇학년?", "curr-4"),
    ("AI윤리와보안, 현장실습 교육과정", "curr-4"),
    ("비교과 활동으로 받는 졸업 인증 점수 제도가 뭐야?", "cert"),
    ("비교과 배점표와 대학 공통 인증 기준은 어디서 봐?", "cert"),
    ("의료와 금융 데이터를 활용하는 학과 실습 방향", "intro"),
    ("학과는 수학과 통계 기반도 교육하나요?", "intro"),
]

def build_report():
    docs = [{"id": i, "title": t, "text": body, "url": u, "approved": True, "years": []}
            for i, t, body, u in DOCS]
    char, word = DocumentIndex(docs), DocumentIndex(docs)
    word.vectorizer = TfidfVectorizer()
    word.matrix = word.vectorizer.fit_transform([r["title"] + " " + r["text"] for r in word.rows])
    result = {}
    for name, idx in (("char", char), ("word", word)):
        rows = []
        for q, expected in CASES:
            ids = [hit["id"] for hit in idx.search(q)]
            rank = ids.index(expected) + 1 if expected in ids else 0
            rows.append({"question": q, "expected": expected, "retrieved": ids, "rank": rank})
        ranks = [row["rank"] for row in rows]
        result[name] = {"top1": ranks.count(1), "top3": sum(r > 0 for r in ranks),
                        "total": len(ranks), "mrr_at_3": sum(1/r for r in ranks if r)/len(ranks),
                        "queries": rows}
    return {"scope": "Public-source retrieval pilot; AI-authored summaries and labels, not human-reviewed, not cohort-specific graduation rules.",
            "source_urls": sorted({row[3] for row in DOCS}), "metrics": result}

if __name__ == "__main__":
    print(json.dumps(build_report(), ensure_ascii=False, indent=2))
