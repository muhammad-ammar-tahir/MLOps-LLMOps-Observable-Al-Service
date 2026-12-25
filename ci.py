"""Local CI: run the tests, then check one model without approving it."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


def run(version):
    with TemporaryDirectory(prefix="ticket-ci-") as directory:
        env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTEST_ADDOPTS="",
                   MLFLOW_TRACKING_URI="sqlite:///" + (Path(directory) / "mlflow.db").as_posix())
        tests = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "tests", "-p", "no:cacheprovider",
             "--basetemp", str(Path(directory) / "pytest")],
            cwd=ROOT, env=env,
        )
        if tests.returncode:
            print(f"Tests failed (exit {tests.returncode}). Gate skipped.")
            return tests.returncode

        print(f"Tests passed. Checking {version}.", flush=True)
        gate = subprocess.run(
            [sys.executable, "release.py", "check", version, "--reports-dir", directory],
            cwd=ROOT,
        )
        return gate.returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    sys.exit(run(parser.parse_args().version))
