# Local CI results

Run from the repository root with the project environment active. Both runs used
Python 3.14.10 and the same 24 frozen tickets from dataset 1.0.0.

| Command | pytest | Accuracy | Macro-F1 | Gate | Exit |
|---|---|---:|---:|---|---:|
| `python ci.py 1.0.0` | 59 passed in 21.97s | 0.916667 | 0.918831 | PASS | 0 |
| `python ci.py 1.1.0-rc.1` | 59 passed in 20.10s | 0.708333 | 0.635167 | FAIL | 1 |

The known-good baseline is 1.0.0. The rejected pre-release 1.1.0-rc.1
passed the behavior tests, including the expected routing regression.
The real gate rejected it because accuracy fell below 0.85 and macro-F1
fell below 0.80. The gate compares unrounded values.

Each run produced one SQLAlchemy deprecation warning from MLflow. Tests used
temporary tracking storage and needed no server. Both runs preserved the
existing report files and the local approval of 1.0.0, verified by file
hashes and modification times. A separate simulated pytest exit of 3
confirmed CI skipped the gate and returned 3.
