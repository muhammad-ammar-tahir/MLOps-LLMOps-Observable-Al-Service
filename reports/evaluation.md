# Support ticket evaluation

MLflow experiment `support-ticket-routing` at Git commit `f0c367dbb605ed5291f5029b665cbc20ff545584`.
Both runs used 24 tickets from `data/golden.csv` version 1.0.0.

SHA-256 `6918d8eac864f4442edf0a6acd840e94a9abe50d8aba5875f56fe4cb8e6303cf`

| Model | MLflow run ID | Accuracy | Macro-F1 |
|---|---|---:|---:|
| 1.0.0 | `64a0a7b96405497a9d50f6b75505af8e` | 0.9167 | 0.9188 |
| 1.1.0-rc.1 | `353ed9c8602e40e089cde88025b278b7` | 0.7083 | 0.6352 |
| Candidate minus baseline | | -0.2083 | -0.2837 |

Planned minimums are 0.85 accuracy and 0.80 macro-F1.

The candidate redirects account access requests to technical support. This changed 5 correct predictions to errors (G07, G08, G09, G10, G11). Corrected errors total 0. Macro-F1 gives each category equal weight, so losing the entire account access route has a large effect even though the other routes still work.
