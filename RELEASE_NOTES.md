# Release notes

## 1.0.0 - known-good baseline

Annotated tag `v1.0.0` targets `79af11ea1a8ed386440ef4e4182e609c9d1c4d63`.
On the 24 frozen cases, 22 were correct. Accuracy 0.9167 and macro-F1 0.9188
exceeded the minimums of 0.85 and 0.80. [Baseline gate](reports/gate-1.0.0.json)

## 1.1.0-rc.1 - rejected pre-release

The candidate redirected account access to technical support. Cases G07 through
G11 regressed with no improvements. Only 17 of 24 were correct. Both accuracy
0.7083 and macro-F1 0.6352 missed the minimums. The [gate](reports/gate-1.1.0-rc.1.json)
returned 1 after tests passed. Approval stayed at 1.0.0.

## Local staging rollback

Use the [README setup](README.md) with the full tagged checkout.
Run `& $py release.py release 1.0.0` to gate and approve the baseline on a
fresh checkout. Run `& $py rollback.py`. It verifies the tag, checks the
baseline, starts staging, restarts with the candidate and attempts promotion
against a temporary approval copy. The rejection preserves approval. Restarting
staging with 1.0.0 performs the actual model rollback.

[Recovery checks](reports/rollback.md) returned HTTP 200 for health and all
four routes. The password ticket returned to account_access. Blank input
returned 422. The baseline gate passed again. The approved service never
ran the candidate. No Git reset or tag change is needed.
