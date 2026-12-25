import json

import pytest

from app.classifier import BASELINE, CANDIDATE
from evaluate import REPORT, evaluate, load_cases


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
    cases = load_cases()
    report = evaluate(cases)
    assert report == json.loads(REPORT.read_text(encoding="utf-8"))
    changed = [r for r in report["predictions"] if r[BASELINE] != r[CANDIDATE]]
    assert changed
    assert all(r[BASELINE] == "account_access" and r[CANDIDATE] == "technical_support"
               for r in changed)


@pytest.mark.parametrize("row,reason", [
    ("1,billing,Duplicate ID", "Invalid ID"),
    ("2,unknown,Help", "Unknown label"),
    ("2,billing,  ", "Invalid ID or ticket"),
    ("2,shipping,Track item", "all four categories"),
])
def test_invalid_dataset(tmp_path, row, reason):
    path = tmp_path / "tickets.csv"
    path.write_text("id,label,text\n1,billing,Refund\n" + row, encoding="utf-8")
    with pytest.raises(ValueError, match=reason):
        load_cases(path)
