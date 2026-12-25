# Local support-ticket router

FastAPI routes synthetic tickets to billing, account access, technical support or shipping.
The mock classifier matches case-insensitive words and phrases in that priority order.
It normalizes punctuation and defaults to technical support. Model 1.1.0-rc.1
deliberately redirects account access to technical support. There is no LLM prompt.

## Assignment evidence

| Task | Files |
|---|---|
| 1. AI service (15) | [API](app/main.py), [rules](app/classifier.py), [request tests](tests/test_api.py) |
| 2. MLflow and reproducibility (15) | [Tracking](track.py), [original run IDs and comparison](reports/evaluation.md) |
| 3. Evaluation and gate (25) | [Golden data](data/golden.csv), [predictions](reports/golden_evaluation.json), [PASS](reports/gate-1.0.0.json), [FAIL](reports/gate-1.1.0-rc.1.json) |
| 4. Monitoring, alerts and drift (20) | [40 records](reports/requests.jsonl), [analysis](reports/monitoring.md) |
| 5. CI/CD, versioning and rollback (15) | [Workflow](ci.py), [CI results](reports/ci.md), [staging recovery](reports/rollback.md) |
| 6. Documentation and evidence (10) | [Dependencies](requirements.txt), [tests](tests/), [release notes](RELEASE_NOTES.md). Screenshot instructions below. |

## Setup in PowerShell

Use a fresh full Git clone with tags. Run from its root. The commands regenerate
reports in that checkout, so keep the original submission checkout separate.
Tested with Python 3.14.10 in an existing shared environment. Set VENV_ROOT to
its directory if it is outside the immediate parent. Use the full interpreter
path throughout. No activation or running MLflow server is required.

```powershell
if (!$env:VENV_ROOT) { $env:VENV_ROOT = (Resolve-Path ../.venv).Path }
$py = Join-Path $env:VENV_ROOT 'Scripts/python.exe'
& $py -c "import sys,pathlib; p=pathlib.Path(sys.argv[1]).resolve(); assert (p/'pyvenv.cfg').is_file() and pathlib.Path(sys.prefix)==p and sys.prefix!=sys.base_prefix; print(sys.version,sys.executable)" $env:VENV_ROOT
git rev-parse 'v1.0.0^{commit}'
& $py -m pip check
& $py -m pip install --dry-run -r requirements.txt
```

Stop if verification fails or the preview would replace shared packages.
If dependencies are missing, run `& $py -m pip install -r requirements.txt`,
then `& $py -m pip check`. The tag must resolve to the commit in the release notes.

## Serve and test

```powershell
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another PowerShell window run the following. Expect health status ok,
then account_access on 1.0.0 and HTTP 422 for blank text. Text must be a
string of 1 to 1,000 characters after trimming. Responses include X-Request-ID.

```powershell
$url = 'http://127.0.0.1:8000'
Invoke-RestMethod "$url/health"
Invoke-RestMethod "$url/predict" -Method Post -ContentType application/json -Body '{"text":"I forgot my password"}'
try { Invoke-RestMethod "$url/predict" -Method Post -ContentType application/json -Body '{"text":"   "}' } catch { [int]$_.Exception.Response.StatusCode }
```

Stop Uvicorn with Ctrl+C. Continue in the original shell.

## Evaluate and compare

```powershell
& $py -m pytest -q tests
& $py evaluate.py
& $py track.py run
& $py track.py ui
```

The frozen synthetic dataset 1.0.0 has six tickets per class. The evaluator
checks its SHA-256. Accuracy is the fraction correctly routed. Macro-F1
averages the four class F1 scores equally. Each F1 balances precision and recall.
The older 32-case dataset is historical and does not drive the gate.

Open [MLflow](http://127.0.0.1:5000), choose **support-ticket-routing**,
select the two run IDs just printed and click **Compare**. Inspect accuracy,
macro_f1 and account_access_route. Each run has predictions.json and metrics.json.
Reruns create new IDs in the ignored mlflow_runs directory. The original IDs
belong to the original store. Stop the UI with Ctrl+C.

## Gate, monitoring and CI

```powershell
& $py release.py check 1.0.0
& $py release.py check 1.1.0-rc.1
$LASTEXITCODE
& $py release.py release 1.0.0
& $py monitor.py
& $py ci.py 1.0.0
$LASTEXITCODE
& $py ci.py 1.1.0-rc.1
$LASTEXITCODE
```

Both unrounded scores must meet their minimums, accuracy 0.85 and macro-F1
0.80. Check only measures. Release writes local approval on success.
The baseline exits 0. The candidate fails both limits and exits 1 after
tests pass. Gate exit 2 means an operational error. CI stops if pytest fails.

Monitoring requires explicit baseline approval. Four induced 422s among
40 requests give 10% errors, above the 5% alert threshold. P95 uses the
38th sorted duration. Valid mean trimmed length rose from 21.65 to 159.50
characters, exceeding the 2x drift threshold. Length alone cannot show
accuracy loss. Request IDs and latency vary by run.

## Staging rollback and recovery

```powershell
& $py rollback.py
Get-Content .release/approved_version
```

Expect the staging password route to change from account_access to
technical_support and back. Check health, all four routes, blank input 422,
the repeated passing gate and unchanged approval 1.0.0. See the release notes.

## Capture the missing screenshots

Use a window capture without private paths or credentials. Save PNGs under
`evidence/`. Use the original store and reports to match the submitted results.

- `mlflow.png` - compare the two original IDs in [the run report](reports/evaluation.md) with both metrics visible.
- `gate.png` - show both gate decisions, scores and thresholds from the two JSON reports.
- `monitoring.png` - display `Get-Content reports/monitoring.md` with the original P95, alert and drift.
- `rollback.png` - display `Get-Content reports/rollback.md` with the staging failure and recovery timeline.
