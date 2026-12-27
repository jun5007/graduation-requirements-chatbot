"""Paired holdout retrieval audit; no new labels or model tuning."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gradbot.chat import DocumentIndex, parse_cohorts
from gradbot.rules import RULES
from scripts.evaluate import HOLDOUT, word_baseline


def wilson(successes: int, total: int) -> list[float] | None:
    if total == 0:
        return None
    z = 1.959963984540054
    p = successes / total
    center = (p + z*z/(2*total))/(1+z*z/total)
    half = z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/(1+z*z/total)
    return [max(0.0, center-half), min(1.0, center+half)]


def paired_counts(rows: list[dict]) -> dict:
    char_only = sum(r["char_rank"] == 1 and r["word_rank"] != 1 for r in rows)
    word_only = sum(r["char_rank"] != 1 and r["word_rank"] == 1 for r in rows)
    both = sum(r["char_rank"] == 1 and r["word_rank"] == 1 for r in rows)
    neither = len(rows) - char_only - word_only - both
    return {"both": both, "char_only": char_only, "word_only": word_only, "neither": neither}


def build_report() -> dict:
    char, word = DocumentIndex(RULES["documents"]), word_baseline()
    rows = []
    for case in HOLDOUT["retrieval"]:
        question, relevant = case["question"], case["relevant"]
        years = parse_cohorts(question)[0]
        row = {"question": question, "relevant": relevant}
        for label, index in (("char", char), ("word", word)):
            hits = [h["id"] for h in index.search(question, years, limit=3)]
            row[label+"_hits"] = hits
            row[label+"_rank"] = hits.index(relevant)+1 if relevant in hits else 0
        rows.append(row)
    metrics = {}
    for label in ("char", "word"):
        ranks = [r[label+"_rank"] for r in rows]
        top1 = ranks.count(1)
        metrics[label] = {"top1": top1, "top3": sum(r>0 for r in ranks),
                          "total": len(ranks), "mrr_at_3": sum(1/r for r in ranks if r)/len(ranks),
                          "top1_wilson_95": wilson(top1, len(ranks))}
    return {"scope": "frozen AI-authored synthetic holdout; no human review or real student population inference",
            "metrics": metrics, "paired_top1": paired_counts(rows), "queries": rows}


if __name__ == "__main__":
    print(json.dumps(build_report(), ensure_ascii=False, indent=2))
