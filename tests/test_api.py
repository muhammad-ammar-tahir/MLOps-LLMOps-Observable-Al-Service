import pytest
from fastapi.testclient import TestClient

from app.classifier import predict
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as api:
        yield api


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "model_version": "1.0.0"}


@pytest.mark.parametrize(("text", "label"), [
    ("  My INVOICE is incorrect  ", "billing"),
    ("I cannot sign-in", "account_access"),
    ("My account is locked", "account_access"),
    ("The app crashes on startup", "technical_support"),
    ("Where is my package?", "shipping"),
    ("Refund my shipping fees", "billing"),
    ("The billboard looks strange", "technical_support"),
    ("  " + "x" * 1000 + "  ", "technical_support"),
])
def test_predict(client, text, label):
    response = client.post("/predict", json={"text": text})
    assert response.status_code == 200
    assert response.json() == {"label": label, "model_version": "1.0.0"}


@pytest.mark.parametrize("body", [
    {}, [], "password", {"text": None}, {"text": 123}, {"text": False},
    {"text": []}, {"text": {}}, {"text": ""}, {"text": " \t\n"},
    {"text": "x" * 1001},
])
def test_invalid_ticket(client, body):
    response = client.post("/predict", json=body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"]


@pytest.mark.parametrize("body", ["", '{"text":'])
def test_missing_or_malformed_body(client, body):
    response = client.post("/predict", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] in {"missing", "json_invalid"}


def test_independent_versions(client):
    ticket = {"text": "I forgot my password"}
    with TestClient(create_app("1.1.0-rc.1")) as candidate:
        assert candidate.get("/health").json()["model_version"] == "1.1.0-rc.1"
        assert candidate.post("/predict", json=ticket).json() == {
            "label": "technical_support", "model_version": "1.1.0-rc.1",
        }
        assert candidate.post("/predict", json={"text": "refund"}).json()["label"] == "billing"
        assert client.post("/predict", json=ticket).json() == {
            "label": "account_access", "model_version": "1.0.0",
        }


def test_unknown_version():
    with pytest.raises(ValueError, match="Unknown model version"):
        create_app("unknown")
    with pytest.raises(ValueError, match="Unknown model version"):
        predict("refund", "unknown")
