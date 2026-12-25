"""Run a local model rollback in staging with python rollback.py."""

import io
import json
import subprocess
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

import release
from app import approval
from app.classifier import BASELINE, CANDIDATE
from app.main import create_app
from evaluate import ROOT, THRESHOLDS

TAG = "refs/tags/v1.0.0"
KNOWN_GOOD = "79af11ea1a8ed386440ef4e4182e609c9d1c4d63"
PASSWORD = "I forgot my password"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify_tag():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    require(git("cat-file", "-t", TAG) == "tag", "Expected an annotated tag")
    commit = git("rev-parse", TAG + "^{commit}")
    require(commit == KNOWN_GOOD, "Unexpected known-good tag target")
    git("diff", "--exit-code", commit, "--", "app", "evaluate.py", "data/golden.csv")
    return commit


def check_gate(directory, version, state):
    promotion = version == CANDIDATE
    action = "release" if promotion else "check"
    with redirect_stdout(io.StringIO()):
        code = release.main([action, version], directory, approval_path=state)
    require(code == (1 if promotion else 0), f"Unexpected {version} gate exit {code}")
    result = json.loads((directory / f"gate-{version}.json").read_text())
    metrics = result["metrics"]
    failed = [key for key, limit in THRESHOLDS.items() if metrics[key] < limit]
    require(result["version"] == version and result["thresholds"] == THRESHOLDS
            and result["decision"] == ("FAIL" if promotion else "PASS")
            and bool(failed) == promotion, f"Unexpected gate evidence for {version}")
    return (f"{version} {action} {result['decision']} (exit {code}) | "
            f"accuracy {metrics['accuracy']:.4f}, macro-F1 {metrics['macro_f1']:.4f}")


def probe(client, version, text, label):
    response = client.post("/predict", json={"text": text})
    body = response.json()
    require(response.status_code == 200 and body == {"model_version": version, "label": label},
            f"Unexpected prediction for {text!r}: {response.status_code} {body}")
    return f"{response.status_code} {body['label']}"


def demonstrate():
    commit = verify_tag()
    original = approval.STATE.read_bytes()
    approved = approval.approved_version()
    require(approved == BASELINE, "Expected baseline approval")
    timeline = []

    with TemporaryDirectory() as temp:
        root = Path(temp)
        shadow = root / "isolated_approval"
        shadow.write_bytes(original)
        timeline.append("Before | " + check_gate(root / "before", BASELINE, shadow))
        timeline.append(f"Approved | {approved}")

        # Each context closes before the next startup. No live app is mutated.
        for phase, selected in [("Start", BASELINE), ("Failure", CANDIDATE), ("Rollback", BASELINE)]:
            records = []
            with TestClient(create_app(selected, record_request=records.append)) as client:
                health = client.get("/health")
                body = health.json()
                require(health.status_code == 200 and body == {"status": "ok", "model_version": selected},
                        f"Unexpected {phase} health response: {health.status_code} {body}")
                expected = "technical_support" if phase == "Failure" else "account_access"
                prediction = probe(client, selected, PASSWORD, expected)
                timeline.append(f"{phase} | /health {health.status_code} {body['status']} "
                                f"{body['model_version']} | password {prediction}")
                if phase == "Failure":
                    timeline.append("Promotion | " + check_gate(root / "promotion", selected, shadow))
                    require(shadow.read_bytes() == original and approval.STATE.read_bytes() == original,
                            "Approval changed during promotion")
                    timeline.append(f"Blocked | approved version unchanged at {approval.approved_version()}")
                if phase == "Rollback":
                    for text, label in [("Please refund my payment", "billing"),
                                        ("The app crashes", "technical_support"),
                                        ("Where is my package?", "shipping")]:
                        timeline.append(f"Recovery | {text} -> {probe(client, selected, text, label)}")
                    invalid = client.post("/predict", json={"text": "   "})
                    require(invalid.status_code == 422, "Blank input was not rejected")
                    timeline.append(f"Recovery | blank text -> {invalid.status_code}")

        timeline.append("After | " + check_gate(root / "after", BASELINE, shadow))
        require(approval.STATE.read_bytes() == original, "Approved service state changed")

    return (
        "# Local model rollback in staging\n\n"
        f"Verified annotated tag `v1.0.0` at `{commit}`. "
        "Each staging restart used a fresh FastAPI TestClient. The real release command "
        "targeted a temporary copy of the approval file. The approved service never ran the candidate.\n\n"
        f'The expected route for "{PASSWORD}" is account_access. '
        "The candidate incorrectly routed it to technical_support. Blocking promotion preserved "
        "approval. Restarting staging with the baseline restored routing.\n\n"
        f"Minimum accuracy {THRESHOLDS['accuracy']:.2f} and macro-F1 {THRESHOLDS['macro_f1']:.2f}.\n\n"
        "```text\n" + "\n".join(timeline) + "\n```\n"
    )


if __name__ == "__main__":
    report = demonstrate()
    release.atomic_write(ROOT / "reports" / "rollback.md", report)
    print(report.split("```text\n")[1].split("```")[0], end="")
