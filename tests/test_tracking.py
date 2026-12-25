import json
from pathlib import Path

from mlflow import MlflowClient

from app.classifier import BASELINE, CANDIDATE
from evaluate import SHA256
from track import EXPERIMENT, markdown, track_pair, tracking_uri


def test_local_tracking(tmp_path):
    runs, report = track_pair(tmp_path, "temporary-test")
    client = MlflowClient(tracking_uri=tracking_uri(tmp_path))
    experiment = client.get_experiment_by_name(EXPERIMENT)
    assert len(client.search_runs([experiment.experiment_id])) == 2
    assert runs[0].info.run_id != runs[1].info.run_id
    evidence = markdown(runs, report)
    for run, version in zip(runs, [BASELINE, CANDIDATE], strict=True):
        assert run.info.run_id in evidence
        assert run.data.params["model_version"] == version
        assert run.data.params["dataset_sha256"] == SHA256
        assert run.data.params["accuracy_threshold"] == "0.85"
        assert run.data.params["macro_f1_threshold"] == "0.80"
        assert run.data.metrics["accuracy"] == report["models"][version]["accuracy"]
        path = Path(client.download_artifacts(run.info.run_id, "predictions.json"))
        assert run.info.artifact_uri.startswith((tmp_path.resolve() / "artifacts").as_uri())
        assert len(json.loads(path.read_text())) == 24
