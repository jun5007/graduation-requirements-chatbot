[한국어 / Original README](README.md) | **English overview**

# Graduation requirements chatbot

**Individual project — rule-based credit checker with document retrieval.** No LLM is used in the application. All rules, courses, documents and student records in the public demo are fictional and cannot establish graduation eligibility.

## Approach
Parse cohort and course records → deterministic rule evaluation; independently retrieve approved documents with character n-gram TF-IDF (2–5 characters) → display answer and references. Unknown cohorts and unsupported rules return an indeterminate result; duplicate courses are counted once, and unfinished courses are excluded.

## Evaluation

| Metric | Development | Holdout | Word TF-IDF holdout |
|---|---:|---:|---:|
| Top-1 retrieval | 37/38 (97.4%) | 17/22 (77.3%) | 6/22 (27.3%) |
| Top-3 retrieval | 38/38 | 21/22 | 8/22 |
| MRR | 0.987 | 0.848 | 0.318 |

Holdout questions were authored by Claude from the fictional documents and committed before evaluation; human review and real student data evaluation remain outstanding. See [human review form](evaluation/HUMAN_REVIEW.md).

## Run
```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
python -m unittest discover -s tests -v
python scripts/evaluate.py
python scripts/compare_retrieval.py
```
Python 3.11, pandas, scikit-learn and Streamlit. [Synthetic rules](data/rules.json), [credit engine](gradbot/rules.py), [retrieval](gradbot/chat.py). Uploaded records are not saved to disk.

## Original vs public and contribution
I researched Soonchunhyang University rules and materials for the original notebook, with Codex assistance. The original is not published because redistributability was not confirmed. Claude assisted the reconstructed public version, testing and documentation. Actual school-rule accuracy remains unverified, including in the original; consult the university.

## Further details
The original README remains the canonical full documentation; this concise English companion preserves the verified scope and limitations. [Portfolio](https://jun5007.github.io/) · [GitHub profile](https://github.com/jun5007)

### Official-public-source retrieval pilot (2027-01-01)
A separate six-document summary corpus from the [department curriculum](https://home.sch.ac.kr/aibigdata/02/0101.jsp), [graduation certification](https://inno.sch.ac.kr/pages/65d5921e9deeed883e0c97e4), and [department introduction](https://home.sch.ac.kr/aibigdata/01/0101.jsp) was evaluated on 12 AI-authored queries. Character TF-IDF achieved Top-1/Top-3 12/12, while word TF-IDF achieved 5/12 and 6/12 (MRR@3 1.000 vs 0.444). This is a small retrieval pilot, not independently reviewed student queries or verified cohort-specific graduation rules. The synthetic rules are unchanged. Empty approved-document sets now return no hits; three new tests passed. Reproduce with `python scripts/evaluate_official_sources.py`.
