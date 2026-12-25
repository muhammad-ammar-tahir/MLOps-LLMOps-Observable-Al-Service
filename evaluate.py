"""Run python evaluate.py to regenerate reports/evaluation.json offline."""

import csv
import json
from pathlib import Path

from sklearn.metrics import accuracy_score, classification_report

from app.classifier import BASELINE, CANDIDATE, predict

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "eval" / "tickets.csv"
REPORT = ROOT / "reports" / "evaluation.json"
LABELS = ["billing", "account_access", "technical_support", "shipping"]


def load_cases(path=DATA):
    with path.open(encoding="utf-8", newline="") as source:
        cases = list(csv.DictReader(source))
    seen = set()
    for line, case in enumerate(cases, start=2):
        case_id = (case.get("id") or "").strip()
        text = (case.get("text") or "").strip()
        if not case_id or case_id in seen or not 1 <= len(text) <= 1000:
            raise ValueError(f"Invalid ID or ticket at line {line}")
        if case.get("label") not in LABELS:
            raise ValueError(f"Unknown label at line {line}")
        seen.add(case_id)
    if {case["label"] for case in cases} != set(LABELS):
        raise ValueError("Dataset must cover all four categories")
    return cases


def evaluate(cases):
    expected = [case["label"] for case in cases]
    results = {}
    rows = [{"id": case["id"], "expected": case["label"]} for case in cases]
    for version in (BASELINE, CANDIDATE):
        predictions = [predict(case["text"], version) for case in cases]
        for row, label in zip(rows, predictions, strict=True):
            row[version] = label
        scores = classification_report(
            expected, predictions, labels=LABELS, output_dict=True, zero_division=0
        )
        results[version] = {
            "accuracy": accuracy_score(expected, predictions),
            "macro_f1": scores["macro avg"]["f1-score"],
            "per_class": {label: scores[label] for label in LABELS},
        }

    return {
        "count": len(rows),
        "models": results,
        "candidate_minus_baseline": {
            key: results[CANDIDATE][key] - results[BASELINE][key]
            for key in ("accuracy", "macro_f1")
        },
        "regressions": [
            row["id"] for row in rows if row[BASELINE] == row["expected"] != row[CANDIDATE]
        ],
        "improvements": [
            row["id"] for row in rows if row[CANDIDATE] == row["expected"] != row[BASELINE]
        ],
        "predictions": rows,
    }


if __name__ == "__main__":
    report = evaluate(load_cases())
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for version, scores in report["models"].items():
        print(f"{version} accuracy={scores['accuracy']:.4f} macro-F1={scores['macro_f1']:.4f}")
    print("Regressions:", report["regressions"])
    print("Improvements:", report["improvements"])
