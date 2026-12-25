"""Run track.py for a verified pair or track.py ui for the same local store."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from app.classifier import BASELINE, CANDIDATE, _RULES
from evaluate import ROOT, evaluate_golden

STORE = ROOT / "mlflow_runs"
EXPERIMENT = "support-ticket-routing"
EXPORT = ROOT / "reports" / "evaluation.md"
THRESHOLDS = {"accuracy": "0.85", "macro_f1": "0.80"}


def tracking_uri(store):
    store.mkdir(parents=True, exist_ok=True)
    return "sqlite:///" + (store.resolve() / "tracking.db").as_posix()


def clean_commit():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    if git("status", "--porcelain", "--", "app", "evaluate.py", "track.py", "data/golden.csv"):
        raise RuntimeError("Commit changes to the evaluator, classifier or dataset first.")
    return git("rev-parse", "HEAD")


def log_model(client, experiment_id, report, version, commit):
    scores = report["models"][version]
    metrics = {key: scores[key] for key in THRESHOLDS}
    params = {
        "git_commit": commit,
        "model_version": version,
        "dataset_version": report["dataset"]["version"],
        "dataset_sha256": report["dataset"]["sha256"],
        "case_count": str(report["count"]),
        "classifier": "casefolded whole words, first matching rule wins",
        "rules_in_priority_order": json.dumps(_RULES),
        "fallback": "technical_support",
        "account_access_route": "technical_support" if version == CANDIDATE else "account_access",
        **{key + "_threshold": value for key, value in THRESHOLDS.items()},
    }
    artifacts = {
        "metrics.json": scores,
        "predictions.json": [
            {"id": row["id"], "expected": row["expected"], "predicted": row[version]}
            for row in report["predictions"]
        ],
    }
    run_id = client.create_run(
        experiment_id, run_name=version, tags={"mlflow.source.git.commit": commit}
    ).info.run_id
    try:
        for key, value in params.items():
            client.log_param(run_id, key, value, synchronous=True)
        for key, value in metrics.items():
            client.log_metric(run_id, key, value, synchronous=True)
        for name, content in artifacts.items():
            client.log_dict(run_id, content, name)
    except Exception:
        client.set_terminated(run_id, status="FAILED")
        raise
    client.set_terminated(run_id)

    run = client.get_run(run_id)
    if (run.info.run_id != run_id or run.info.experiment_id != experiment_id
            or run.info.status != "FINISHED" or run.data.params != params
            or run.data.metrics != metrics or run.data.tags["mlflow.source.git.commit"] != commit):
        raise RuntimeError(f"Run metadata mismatch for {run_id}")
    for name, content in artifacts.items():
        path = Path(client.download_artifacts(run_id, name))
        if json.loads(path.read_text(encoding="utf-8")) != content:
            raise RuntimeError(f"Artifact mismatch for {run_id}/{name}")
    return run


def track_pair(store, commit):
    from mlflow import MlflowClient

    report = evaluate_golden()
    client = MlflowClient(tracking_uri=tracking_uri(store))
    experiment = client.get_experiment_by_name(EXPERIMENT)
    experiment_id = experiment.experiment_id if experiment else client.create_experiment(
        EXPERIMENT, artifact_location=(store.resolve() / "artifacts").as_uri()
    )
    runs = [log_model(client, experiment_id, report, v, commit) for v in (BASELINE, CANDIDATE)]
    return runs, report


def markdown(runs, report):
    params = runs[0].data.params
    lines = [
        "# Support ticket evaluation",
        "",
        f"MLflow experiment `{EXPERIMENT}` at Git commit `{params['git_commit']}`.",
        f"Both runs used {report['count']} tickets from `data/golden.csv` "
        f"version {params['dataset_version']}.",
        "",
        f"SHA-256 `{params['dataset_sha256']}`",
        "",
        "| Model | MLflow run ID | Accuracy | Macro-F1 |",
        "|---|---|---:|---:|",
    ]
    for run in runs:
        m = run.data.metrics
        lines.append(f"| {run.data.params['model_version']} | `{run.info.run_id}` | "
                     f"{m['accuracy']:.4f} | {m['macro_f1']:.4f} |")
    delta = report["candidate_minus_baseline"]
    lines.extend([
        f"| Candidate minus baseline | | {delta['accuracy']:+.4f} | {delta['macro_f1']:+.4f} |",
        "",
        f"Planned minimums are {params['accuracy_threshold']} accuracy and "
        f"{params['macro_f1_threshold']} macro-F1.",
        "",
        "The candidate redirects account access requests to technical support. "
        f"This changed {len(report['regressions'])} correct predictions to errors "
        f"({', '.join(report['regressions'])}). "
        f"Corrected errors total {len(report['improvements'])}. "
        "Macro-F1 gives each category equal weight, so losing the entire account access "
        "route has a large effect even though the other routes still work.",
    ])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "ui"], nargs="?", default="run")
    if parser.parse_args().command == "ui":
        subprocess.run([sys.executable, "-m", "mlflow", "ui", "--backend-store-uri",
                        tracking_uri(STORE), "--host", "127.0.0.1", "--port", "5000",
                        "--no-serve-artifacts"], cwd=ROOT, check=True)
        return
    runs, report = track_pair(STORE, clean_commit())
    EXPORT.parent.mkdir(exist_ok=True)
    EXPORT.write_text(markdown(runs, report), encoding="utf-8")
    print(EXPORT.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
