"""Check or release a model with python release.py {check,release} VERSION."""

import argparse
import json
import math
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from app import approval
from app.classifier import validate_version
from evaluate import ROOT, SHA256, THRESHOLDS, evaluate_golden


def gate(version):
    validate_version(version)
    report = evaluate_golden()
    if report["dataset"]["sha256"] != SHA256:
        raise ValueError("Frozen dataset checksum mismatch")
    scores = report["models"][version]
    metrics, reasons = {}, []
    for key, threshold in THRESHOLDS.items():
        value = scores.get(key)
        if (type(value) not in (float, int) or not 0 <= value <= 1
                or not math.isfinite(value)):
            raise ValueError(f"Missing or invalid {key}: {value!r}")
        metrics[key] = value
        if value < threshold:
            reasons.append(f"{key} {value} < {threshold:.2f}")
    return {
        "version": version,
        "dataset": report["dataset"],
        "case_count": report["count"],
        "metrics": metrics,
        "thresholds": THRESHOLDS,
        "decision": "FAIL" if reasons else "PASS",
        "reasons": reasons or ["Both scores meet their minimums"],
    }


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as f:
        temp = Path(f.name)
    try:
        temp.write_text(text, encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def main(argv=None, reports=ROOT / "reports", *, approval_path=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "release"])
    parser.add_argument("version")
    parser.add_argument("--reports-dir", type=Path, default=reports)
    args = parser.parse_args(argv)
    try:
        result = gate(args.version)
        evidence = json.dumps(result, indent=2, allow_nan=False)
        atomic_write(args.reports_dir / f"gate-{args.version}.json", evidence + "\n")
        print(evidence)
        if result["decision"] == "FAIL":
            return 1
        if args.action == "release":
            atomic_write(approval_path or approval.STATE, args.version + "\n")
            print(f"Approved {args.version} for the next startup")
        return 0
    except Exception as exc:
        print(f"ERROR version={args.version} thresholds={THRESHOLDS}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
