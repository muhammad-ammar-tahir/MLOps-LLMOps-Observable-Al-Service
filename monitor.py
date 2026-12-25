"""Run a fresh, in-memory monitoring sample with python monitor.py."""

import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean

from fastapi.testclient import TestClient

from app import approval
from app.classifier import BASELINE
from app.main import create_app

REPORTS = Path(__file__).resolve().parent / "reports"
ERROR_LIMIT = 0.05
DRIFT_LIMIT = 2
# Five intended tickets per class. The first four also have longer paraphrases.
TICKETS = {
    "billing": [
        "I need a refund.", "My invoice is wrong.", "I was charged twice.",
        "My payment failed.", "Please cancel my subscription.",
    ],
    "account_access": [
        "I lost my password.", "I cannot sign in.", "My account is locked.",
        "My reset link expired.", "I need help with 2FA.",
    ],
    "technical_support": [
        "The app crashes.", "Search is slow.", "I see an error on startup.",
        "My screen freezes.", "The export button is not working.",
    ],
    "shipping": [
        "Where is my shipment?", "My parcel is late.", "Can I change my delivery date?",
        "The tracking page is empty.", "My package never arrived.",
    ],
}
DETAILS = [
    "I first noticed this yesterday evening and checked again this morning. "
    "Could you explain what to do next and how long it usually takes?",
    "I have already read the help article but it does not cover my situation. "
    "Could someone look into this and walk me through the next steps?",
    "This is the second time this month that I have needed help with this issue. "
    "Please let me know if you need any more information to investigate.",
    "I tried the suggestions in the help center earlier today without success. "
    "Is there another way to resolve this before the end of the week?",
]


def simulate():
    if not approval.STATE.is_file() or approval.approved_version() != BASELINE:
        raise RuntimeError("The baseline must be approved before this simulation")
    records = []
    with TestClient(create_app(record_request=records.append)) as client:
        def send(window, payload, label=None):
            index = len(records)
            response = client.post("/predict", json=payload)
            if len(records) != index + 1:
                raise RuntimeError("Expected one log entry per request")
            row = records[-1]
            row["window"] = window
            expected_status = 200 if label else 422
            if (row["request_id"] != response.headers["X-Request-ID"]
                    or row["model_version"] != BASELINE or row["path"] != "/predict"
                    or row["method"] != "POST" or row["status"] != response.status_code
                    or row["status"] != expected_status):
                raise RuntimeError(f"Unexpected record at request {index + 1}")
            if label and (response.json()["label"] != label
                          or row["text_length"] != len(payload["text"].strip())):
                raise RuntimeError("Unexpected routing or length")

        for label, texts in TICKETS.items():
            for text in texts:
                send("reference", {"text": text}, label)
        for label, texts in TICKETS.items():
            for text, detail in zip(texts[:4], DETAILS, strict=True):
                send("current", {"text": f"  {text} {detail}  "}, label)
        for invalid in [{}, {"text": 42}, {"text": "   "}, {"text": None}]:
            send("current", invalid)

    if len(records) != 40 or len({r["request_id"] for r in records}) != 40:
        raise RuntimeError("Expected 40 records with distinct IDs")
    return records


def summarize(rows):
    durations = sorted(r["elapsed_ms"] for r in rows)
    rank = math.ceil(0.95 * len(rows))
    counts = Counter(r["status"] for r in rows)
    errors = sum(n for code, n in counts.items() if not 200 <= code < 300)
    rate = errors / len(rows)
    windows = {}
    for name in ("reference", "current"):
        sample = [r for r in rows if r["window"] == name]
        lengths = [r["text_length"] for r in sample if 200 <= r["status"] < 300]
        windows[name] = (len(sample), len(lengths), mean(lengths))
    ratio = windows["current"][2] / windows["reference"][2]
    return {
        "total": len(rows), "errors": errors, "rate": rate, "validation": counts[422],
        "server": sum(n for code, n in counts.items() if 500 <= code < 600),
        "alert": rate > ERROR_LIMIT, "rank": rank, "p95": durations[rank - 1],
        "windows": windows, "ratio": ratio, "drift": ratio >= DRIFT_LIMIT,
    }


def render(rows):
    s = summarize(rows)
    lines = [
        f"# Monitoring | {rows[0]['model_version']} | POST /predict",
        "",
        f"Requests {s['total']} | Unique IDs {len({r['request_id'] for r in rows})} | "
        f"Non-2xx {s['errors']} | Error rate {s['rate']:.1%}",
        f"Induced 422 responses {s['validation']} | Server errors (5xx) {s['server']}",
        f"Alert {'YES' if s['alert'] else 'NO'} when error rate > {ERROR_LIMIT:.0%}",
        f"P95 {s['p95']:.6f} ms (nearest rank {s['rank']} of {s['total']}, sorted ascending)",
        "",
        "| Window | Total | Valid | Mean trimmed characters (valid only) |",
        "|---|---:|---:|---:|",
    ]
    for name, (size, valid, average) in s["windows"].items():
        lines.append(f"| {name} | {size} | {valid} | {average:.2f} |")
    lines.extend([
        "",
        f"Current / reference {s['ratio']:.3f}x | Drift {'YES' if s['drift'] else 'NO'} "
        f"at >= {DRIFT_LIMIT}x",
        "",
        "Each class contributed five valid reference tickets and four valid current tickets. "
        "The four intentional validation failures triggered the alert. "
        "Longer inputs alone do not establish lower accuracy. Check predictions against "
        "labeled examples to measure accuracy.",
    ])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    records = simulate()
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "requests.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in records), encoding="utf-8"
    )
    summary = render(records)
    (REPORTS / "monitoring.md").write_text(summary, encoding="utf-8")
    print(summary)
