import json
import math

import pytest
from fastapi.testclient import TestClient

import release
from app import approval
from app.classifier import BASELINE, CANDIDATE
from app.main import create_app


@pytest.fixture
def state(tmp_path, monkeypatch):
    path = tmp_path / "approved_version"
    monkeypatch.setattr(approval, "STATE", path)
    return path


def mock_scores(monkeypatch, metrics, checksum=release.SHA256):
    monkeypatch.setattr(release, "evaluate_golden", lambda: {
        "dataset": {"sha256": checksum}, "count": 24, "models": {CANDIDATE: metrics},
    })


@pytest.mark.parametrize("accuracy,f1,code", [
    (0.85, 0.80, 0),
    (math.nextafter(0.85, 0), 1, 1),
    (1, math.nextafter(0.80, 0), 1),
])
def test_unrounded_limits(monkeypatch, state, tmp_path, accuracy, f1, code):
    mock_scores(monkeypatch, {"accuracy": accuracy, "macro_f1": f1})
    assert release.main(["check", CANDIDATE], tmp_path) == code
    assert not state.exists()


@pytest.mark.parametrize("key", ["accuracy", "macro_f1"])
@pytest.mark.parametrize("bad", [None, True, "1", -0.01, 1.01, math.nan, math.inf, -math.inf])
def test_invalid_metrics(monkeypatch, state, tmp_path, key, bad):
    metrics = {"accuracy": 1, "macro_f1": 1}
    if bad is None:
        del metrics[key]
    else:
        metrics[key] = bad
    mock_scores(monkeypatch, metrics)
    state.write_text(BASELINE)
    assert release.main(["release", CANDIDATE], tmp_path) == 2
    assert state.read_text() == BASELINE


def test_operational_errors(monkeypatch, state, tmp_path):
    mock_scores(monkeypatch, {"accuracy": 1, "macro_f1": 1}, "changed")
    assert release.main(["release", CANDIDATE], tmp_path) == 2
    assert release.main(["release", "unknown"], tmp_path) == 2
    assert not state.exists()


def test_release_and_rejection(state, tmp_path, monkeypatch):
    assert release.main(["release", BASELINE], tmp_path) == 0
    assert state.read_text().strip() == BASELINE
    before = state.stat().st_mtime_ns
    assert release.main(["release", CANDIDATE], tmp_path) == 1
    assert state.read_text().strip() == BASELINE
    assert state.stat().st_mtime_ns == before
    for version, decision in [(BASELINE, "PASS"), (CANDIDATE, "FAIL")]:
        evidence = json.loads((tmp_path / f"gate-{version}.json").read_text())
        assert evidence["decision"] == decision
    monkeypatch.setenv("MODEL_VERSION", CANDIDATE)
    assert TestClient(create_app()).get("/health").json()["model_version"] == BASELINE
    state.write_text(CANDIDATE)
    monkeypatch.delenv("MODEL_VERSION")
    assert TestClient(create_app()).get("/health").json()["model_version"] == CANDIDATE
