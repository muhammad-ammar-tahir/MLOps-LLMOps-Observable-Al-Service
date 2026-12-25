import json
from collections import Counter
from unittest.mock import Mock

import pytest

from app.classifier import BASELINE, CANDIDATE
from evaluate import DATA, LABELS, REPORT, evaluate, evaluate_golden, load_cases


def test_known_scores_and_regression():
    cases = [
        {"id": "1", "label": "account_access", "text": "My account is locked"},
        {"id": "2", "label": "billing", "text": "Refund please"},
        {"id": "3", "label": "shipping", "text": "Track my parcel"},
        {"id": "4", "label": "technical_support", "text": "App crashes"},
    ]
    report = evaluate(cases)
    assert report["models"][BASELINE]["accuracy"] == 1
    assert report["candidate_minus_baseline"]["accuracy"] == -0.25
    candidate = report["models"][CANDIDATE]
    assert candidate["macro_f1"] == pytest.approx((1 + 1 + 0 + 2 / 3) / 4)
    assert candidate["per_class"]["account_access"]["recall"] == 0
    assert report["regressions"] == ["1"]
    assert report["improvements"] == []


def test_report_matches_current_predictions():
    report = evaluate_golden()
    assert report == json.loads(REPORT.read_text(encoding="utf-8"))
    changed = [r for r in report["predictions"] if r[BASELINE] != r[CANDIDATE]]
    assert changed
    assert all(r[BASELINE] == "account_access" and r[CANDIDATE] == "technical_support"
               for r in changed)


def test_golden_dataset():
    cases = load_cases()
    assert len(cases) == len({c["id"] for c in cases}) == 24
    assert Counter(c["label"] for c in cases) == {label: 6 for label in LABELS}


@pytest.mark.parametrize(("field", "replacement", "reason"), [
    ("expected_label", "label", "schema"),
    ("G02,", "G01,", "duplicate ID"),
    ("G02,", ",", "Missing"),
    ("G02,", "G02,extra,", "column count"),
    ("billing", "other", "Unknown label"),
    ("billing", "shipping", "six cases"),
    ("invoice", "statement", "Checksum"),
])
def test_invalid_dataset(field, replacement, reason):
    raw = DATA.read_bytes().replace(field.encode(), replacement.encode(), 1)
    with pytest.raises(ValueError, match=reason):
        load_cases(Mock(read_bytes=lambda: raw))


def test_normalized_duplicate():
    raw = DATA.read_bytes()
    lines = raw.splitlines()
    lines[1] = b"G01,  WHEN   will the refund reach my card? ,billing"
    with pytest.raises(ValueError, match="duplicate text"):
        load_cases(Mock(read_bytes=lambda: b"\n".join(lines)))
