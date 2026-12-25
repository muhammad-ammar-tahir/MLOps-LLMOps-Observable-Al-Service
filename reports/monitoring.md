# Monitoring | 1.0.0 | POST /predict

Requests 40 | Unique IDs 40 | Non-2xx 4 | Error rate 10.0%
Induced 422 responses 4 | Server errors (5xx) 0
Alert YES when error rate > 5%
P95 3.631600 ms (nearest rank 38 of 40, sorted ascending)

| Window | Total | Valid | Mean trimmed characters (valid only) |
|---|---:|---:|---:|
| reference | 20 | 20 | 21.65 |
| current | 20 | 16 | 159.50 |

Current / reference 7.367x | Drift YES at >= 2x

Each class contributed five valid reference tickets and four valid current tickets. The four intentional validation failures triggered the alert. Longer inputs alone do not establish lower accuracy. Check predictions against labeled examples to measure accuracy.
