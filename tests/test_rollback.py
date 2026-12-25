from app import approval
from rollback import demonstrate


def test_staging_rollback(tmp_path, monkeypatch):
    state = tmp_path / "approved_version"
    state.write_text("1.0.0\n")
    monkeypatch.setattr(approval, "STATE", state)
    report = demonstrate()
    assert state.read_text() == "1.0.0\n"
    expected = [
        "Before | 1.0.0 check PASS (exit 0)",
        "Start | /health 200 ok 1.0.0 | password 200 account_access",
        "Failure | /health 200 ok 1.1.0-rc.1 | password 200 technical_support",
        "Promotion | 1.1.0-rc.1 release FAIL (exit 1)",
        "Blocked | approved version unchanged at 1.0.0",
        "Rollback | /health 200 ok 1.0.0 | password 200 account_access",
        "-> 200 billing", "-> 200 technical_support", "-> 200 shipping",
        "blank text -> 422", "After | 1.0.0 check PASS (exit 0)",
    ]
    for item in expected:
        assert item in report
        report = report.split(item, 1)[1]
