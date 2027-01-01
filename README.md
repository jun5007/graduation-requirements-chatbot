**한국어 / Original** · [English overview](README_EN.md)

# 졸업요건 챗봇

**Rule-based graduation checker with document search** · 개인 프로젝트

학번과 이수내역을 바탕으로 남은 졸업요건을 계산하고, 관련 문서를 함께 보여 주는 챗봇입니다.

> **모든 학점, 과목, 점수와 문서는 가상입니다.** 실제 대학의 졸업요건이 아니므로 졸업 판단에 사용할 수 없습니다.

![질문에 규칙으로 답하고 관련 문서를 보여 주는 화면](docs/images/answer.png)

## 해결하려는 문제

졸업요건은 학번마다 다르고 학점, 필수과목, 인증, 봉사처럼 서로 다른 조건이 섞여 있습니다. 이 프로젝트는 계산과 문서 검색을 나누고, **근거가 없는 기준은 추측하지 않고 "판단 불가"로 답합니다.**

```mermaid
flowchart LR
  Q[질문] --> P[학번 해석]
  P --> R[규칙으로 답변 계산]
  P --> S[승인 문서 검색]
  F[이수과목 파일] --> R
  R --> A[답변과 근거 문서]
  S --> A
```

| 잘못되기 쉬운 상황 | 처리 방법 |
|---|---|
| 다른 학번의 기준을 적용 | 등록되지 않은 학번은 "판단 불가" |
| "2022학번 말고 2023학번" | 제외한 학번을 따로 해석 |
| 재수강과 중복 과목 | 한 번만 계산 |
| 수강 중이거나 성적이 없는 과목 | 취득학점에서 제외 |
| 과목명만 같은 과목 | "확인 필요"로 표시 |
| 총점은 넘지만 필수활동이 빠짐 | 충족으로 처리하지 않음 |
| 확정되지 않은 문서 | 승인하기 전에는 검색에서 제외 |

## 데이터

| 파일 | 내용 |
|---|---|
| [`rules.json`](data/rules.json) | 가상 2022학번의 학점 기준, 필수과목 15개, 중핵교양 기준. 졸업인증 총점은 2019~2026학번 |
| 같은 파일의 `documents` | 가상 안내문 7개. 1개는 승인 전 상태를 시험하는 초안 |
| [`courses_sample.csv`](data/courses_sample.csv) | 가상 학생의 이수내역 12행 |

## 실행

Python 3.11에서 확인했습니다.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

파일을 올리지 않으면 가상 학생의 예시로 실행됩니다. 필요한 열은 [예시 파일](data/courses_sample.csv)에서 볼 수 있습니다. 앱은 올린 파일을 디스크에 저장하지 않습니다.

## 테스트

```powershell
python -m unittest discover -s tests -v
```

자동 테스트로 학점 계산, 필수과목, 학번 해석, 문서 검색, 화면 실행을 확인합니다.

## 정확도 측정

```powershell
python scripts/evaluate.py
```

두 종류의 가상 문항으로 잽니다. **개발 문항**은 코드를 고치면서 함께 본 문항이고, **홀드아웃 문항**은 코드를 고친 뒤 새로 써서 [측정 전에 커밋](evaluation/holdout.json)한 문항입니다.

| 항목 | 개발 문항 | 홀드아웃 문항 | 단어 TF-IDF 기준선(홀드아웃) |
|---|---:|---:|---:|
| 학점 계산 | 26/26 | - | - |
| 답변에 필요한 내용 포함 | 12/12 | 15/15 | - |
| 검색 1순위 적중 | 37/38 (97.4%) | **17/22 (77.3%)** | 6/22 (27.3%) |
| 검색 3순위 안 적중 | 38/38 | 21/22 (95.5%) | 8/22 (36.4%) |
| MRR | 0.987 | 0.848 | 0.318 |

- **처음 보는 질문에서는 1순위 적중이 20%p가량 낮습니다.** 개발 문항 점수는 문항에 맞춰 고친 결과가 섞여 있어 그대로 성능으로 볼 수 없습니다.
- 글자 단위(2~5글자) TF-IDF를 고른 이유는 조사와 어미가 붙는 한국어에서 띄어쓰기 단위 검색이 질문의 절반 이상을 아예 찾지 못했기 때문입니다.
- 남은 오답은 "신입생", "수업", "항목"처럼 문서에 없는 표현과, "영역", "점"처럼 여러 문서에 나오는 표현에서 생겼습니다. 홀드아웃에 맞춰 코드를 고치지는 않았습니다.
- 홀드아웃 문항은 규정 문서를 읽은 Claude가 썼고 사람이 아직 검토하지 않았습니다. 문서도 7개뿐이라 실제 학생 질문의 성능을 뜻하지 않습니다. [문항별 사람 검토표](evaluation/HUMAN_REVIEW.md)를 사용해 별도 검토할 수 있습니다.
- `python scripts/compare_retrieval.py`는 동일한 22개 질문의 결과·순위, 두 방식의 문항별 적중 차이와 Top-1 Wilson 95% 구간을 JSON으로 출력합니다. 이 구간은 작은 가상 문항 집합의 불확실성을 설명하기 위한 참고값이며 실제 학생 집단에 대한 일반화 근거가 아닙니다.

## 사용 기술

Python, pandas, scikit-learn(TF-IDF), Streamlit

## 구조

| 파일 | 역할 |
|---|---|
| [`data/rules.json`](data/rules.json) | 가상 규정과 검색 문서 |
| [`gradbot/rules.py`](gradbot/rules.py) | 이수내역 정리와 졸업요건 진단 |
| [`gradbot/chat.py`](gradbot/chat.py) | 학번 해석, TF-IDF 검색, 답변 |
| [`app.py`](app.py) | Streamlit 화면 |
| [`scripts/evaluate.py`](scripts/evaluate.py) | 계산, 답변, 검색 정확도 측정 |

## 한계

- **LLM을 사용하지 않습니다.** 답변 문장은 규칙으로 만들며, 검색된 문서는 근거로 함께 보여 줄 뿐 답변 내용을 바꾸지 않습니다.
- 검색은 글자 단위 TF-IDF라서 뜻이 같아도 표현이 다르면 순위가 밀릴 수 있습니다.
- 키워드로 질문을 구분하므로 예상하지 못한 표현에는 답하지 못할 수 있습니다.
- 학점과 필수과목은 가상 2022학번 기준만 있습니다.

## 원본과 공개본의 차이

| 구분 | 원본 (비공개) | 이 저장소 (공개) |
|---|---|---|
| 자료 | 순천향대학교 누리집과 학과 안내자료를 직접 조사해 정리 | 모두 가상 규정 |
| 형태 | Jupyter 노트북 | Python 모듈, Streamlit 화면, 자동 테스트 |
| 개발 도구 | Codex 활용 | 재구성, 테스트, 문서 작성에 Claude 활용 |

원본 자료에는 확정 전 시안과 학교 포털 화면이 섞여 있고 재배포가 허용되는지 확인하지 못해 공개하지 않습니다. 원본도 학교의 공식 검증을 받은 적이 없으므로 실제 졸업 여부는 학교에 확인해야 합니다.

공개본으로 옮기면서 과목코드가 비어 있는 서로 다른 과목이 하나로 합쳐지던 오류를 고쳤습니다.

## 이용 조건

별도의 오픈소스 라이선스를 지정하지 않았습니다. 코드를 다시 쓰려면 먼저 문의해 주세요. 외부 라이브러리는 각각의 라이선스를 따릅니다.

### Docker demo / 컨테이너 데모

공개 예제 데이터만 포함하는 컨테이너 실행 환경입니다. 실제 개인 자료나 API 키를 이미지에 복사하지 않습니다. 로컬에서 사용할 경우 깨끗한 공개 저장소 사본으로 빌드해 주세요.

```bash
docker build -t portfolio-demo .
docker run --rm -p 127.0.0.1:8501:8501 portfolio-demo
```

Open http://localhost:8501. The CI checks the dependency installation, non-root user and HTTP health endpoint; this is not a live-model accuracy or production deployment test. / 컨테이너 기동 검사는 실사용 정확도나 상용 배포를 의미하지 않습니다.

### Input integrity / 입력 검증

Ambiguous columns, missing course identifiers, mixed identified/unidentified student records, invalid replacement approvals and non-finite replacement credits are rejected. Tests use fictional rules; the university's actual regulation accuracy remains unverified.

같은 의미의 중복 열·과목 식별자 누락·학번 혼재·유효하지 않은 대체 승인과 학점 입력을 차단합니다. 테스트는 가상 규정 기준입니다.

## 공식 공개자료 기반 검색 파일럿 (2027-01-01)
[학과 교육과정](https://home.sch.ac.kr/aibigdata/02/0101.jsp), [다면적졸업인증제](https://inno.sch.ac.kr/pages/65d5921e9deeed883e0c97e4), [학과 소개](https://home.sch.ac.kr/aibigdata/01/0101.jsp)를 바탕으로 **별도의** 6개 요약 문서, AI 작성 질의·관련 문서 라벨 12개를 구성했다. 원본 가상 규정/홀드아웃은 변경하지 않았다.
| 방법 | Top-1 | Top-3 | MRR@3 |
|---|---:|---:|---:|
| 단어 TF-IDF | 5/12 | 6/12 | 0.444 |
| 문자 n-gram TF-IDF | 12/12 | 12/12 | 1.000 |
로컬 Python 3.12/scikit-learn 1.8.0에서 `python scripts/evaluate_official_sources.py`로 측정했다. 문서·질의가 작고 AI 작성이므로 독립적 학생 질문 평가가 아니다. 학번별 실제 졸업학점·필수 과목·인증 세부기준은 확인하지 못했으며 계산기의 가상 기준과 섞지 않았다. 승인 문서가 없을 때 검색을 안전하게 빈 결과로 처리하도록 수정했고 신규 회귀 테스트 3개 및 기존 22개 검색 홀드아웃 결과 동일성을 확인했다.
