from pathlib import Path

from .classifier import BASELINE, validate_version

STATE = Path(__file__).resolve().parents[1] / ".release" / "approved_version"


def approved_version():
    try:
        version = STATE.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        # A fresh clone starts with the original default until the first approval.
        return BASELINE
    validate_version(version)
    return version
