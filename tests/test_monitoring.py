import json

from fastapi.testclient import TestClient

from app.main import create_app
from monitor import summarize


def test_rank_and_threshold_boundaries():
    rows = [
        {"elapsed_ms": n, "status": 200, "window": "reference" if n <= 10 else "current",
         "text_length": 10 if n <= 10 else 20}
        for n in range(20, 0, -1)
    ]
    rows[0].update(status=422, text_length=None)
    stats = summarize(rows)
    assert stats["rank"] == stats["p95"] == 19
    assert stats["rate"] == 0.05 and not stats["alert"]
    assert stats["windows"]["current"] == (10, 9, 20)
    assert stats["ratio"] == 2 and stats["drift"]
    rows[1].update(status=503, text_length=None)
    rows[2]["text_length"] = 19
    stats = summarize(rows)
    assert stats["errors"] == 2 and stats["alert"]
    assert stats["validation"] == stats["server"] == 1
    assert stats["ratio"] < 2 and not stats["drift"]
    assert summarize(rows[1:])["rank"] == 19


def test_sanitized_records():
    records = []
    api = create_app(record_request=records.append)

    @api.get("/broken")
    def broken():
        raise RuntimeError("private")

    with TestClient(api) as client:
        responses = [
            client.get("/health?token=private"),
            client.post("/predict", json={"text": "  private  "}),
            client.post("/predict", json={"text": ["private"]}),
            client.get("/private"),
            client.get("/broken"),
        ]
    assert [r["status"] for r in records] == [200, 200, 422, 404, 500]
    assert [r["text_length"] for r in records] == [None, 7, None, None, None]
    assert "private" not in json.dumps(records)
    assert len({r["request_id"] for r in records}) == 5
    for response, row in zip(responses, records, strict=True):
        assert response.headers["X-Request-ID"] == row["request_id"]
        assert row["elapsed_ms"] >= 0
