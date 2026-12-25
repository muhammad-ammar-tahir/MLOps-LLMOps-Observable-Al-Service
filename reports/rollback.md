# Local model rollback in staging

Verified annotated tag `v1.0.0` at `79af11ea1a8ed386440ef4e4182e609c9d1c4d63`. Each staging restart used a fresh FastAPI TestClient. The real release command targeted a temporary copy of the approval file. The approved service never ran the candidate.

The expected route for "I forgot my password" is account_access. The candidate incorrectly routed it to technical_support. Blocking promotion preserved approval. Restarting staging with the baseline restored routing.

Minimum accuracy 0.85 and macro-F1 0.80.

```text
Before | 1.0.0 check PASS (exit 0) | accuracy 0.9167, macro-F1 0.9188
Approved | 1.0.0
Start | /health 200 ok 1.0.0 | password 200 account_access
Failure | /health 200 ok 1.1.0-rc.1 | password 200 technical_support
Promotion | 1.1.0-rc.1 release FAIL (exit 1) | accuracy 0.7083, macro-F1 0.6352
Blocked | approved version unchanged at 1.0.0
Rollback | /health 200 ok 1.0.0 | password 200 account_access
Recovery | Please refund my payment -> 200 billing
Recovery | The app crashes -> 200 technical_support
Recovery | Where is my package? -> 200 shipping
Recovery | blank text -> 422
After | 1.0.0 check PASS (exit 0) | accuracy 0.9167, macro-F1 0.9188
```
