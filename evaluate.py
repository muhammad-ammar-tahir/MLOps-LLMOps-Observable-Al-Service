"""Run python evaluate.py to regenerate reports/golden_evaluation.json offline."""

import csv
import hashlib
import io
import json
import unicodedata
from collections import Counter
from pathlib import Path

from sklearn.metrics import accuracy_score, classification_report

from app.classifier import BASELINE, CANDIDATE, predict

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "golden.csv"
REPORT = ROOT / "reports" / "golden_evaluation.json"
LABELS = ["billing", "account_access", "technical_support", "shipping"]


THRESHOLDS = {"accuracy": 0.85, "macro_f1": 0.80}
DATASET_VERSION = "1.0.0"
SHA256 = "6918d8eac864f4442edf0a6acd840e94a9abe50d8aba5875f56fe4cb8e6303cf"


def load_cases(path=DATA):
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    if reader.fieldnames != ["id", "text", "expected_label"]:
        raise ValueError("Expected schema: id,text,expected_label")
    ids, texts = set(), set()
    cases = []
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Wrong column count at line {reader.line_num}")
        case_id = row["id"].strip()
        text = row["text"].strip()
        normalized = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
        if not case_id or case_id in ids:
            raise ValueError(f"Missing or duplicate ID at line {reader.line_num}")
        if not 1 <= len(text) <= 1000 or normalized in texts:
            raise ValueError(f"Invalid or duplicate text at line {reader.line_num}")
        if row["expected_label"] not in LABELS:
            raise ValueError(f"Unknown label at line {reader.line_num}")
        ids.add(case_id)
        texts.add(normalized)
        cases.append({"id": case_id, "text": text, "label": row["expected_label"]})
    if Counter(c["label"] for c in cases) != {label: 6 for label in LABELS}:
        raise ValueError("Expected six cases per label")
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError(f"Checksum mismatch for frozen dataset {DATASET_VERSION}")
    return cases


def evaluate_golden():
    report = evaluate(load_cases())
    report["dataset"] = {"file": "data/golden.csv", "version": DATASET_VERSION, "sha256": SHA256}
    return report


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
    report = evaluate_golden()
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("Model          Accuracy  Macro-F1")
    for version, scores in report["models"].items():
        print(f"{version:<14} {scores['accuracy']:.4f}    {scores['macro_f1']:.4f}")
        for row in report["predictions"]:
            if row[version] != row["expected"]:
                print(f"  {row['id']}: {row['expected']} -> {row[version]}")
    print("Regressions:", report["regressions"])
    print("Improvements:", report["improvements"])
