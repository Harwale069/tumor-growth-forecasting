# Aggregate baseline comparison

Metric: RMSE of log tumor volume; lower is better.

| Evaluation | GRU | Gompertz | Persistence | Exponential |
|---|---:|---:|---:|---:|
| Random model split | 0.2315 | 0.2643 | 0.2584 | 0.5689 |
| Held-out group split | 0.2614 | 0.3008 | 0.3224 | 0.4627 |

These are previously recorded aggregate results from the earlier combined-data experiments, not a fresh independent reproduction. Those runs used the combined dataset that included the PDXE component. The public repository currently includes only the breast-only derivative because PDXE reuse terms are unclear, so these metrics cannot be reproduced from `breast_long.csv` alone. The held-out experiment/group evaluation is the more conservative estimate. An earlier leakage audit found substantial overlap among related patient/model series when using random model-level splits. Always document the precise grouping and use a patient- or experiment-independent test where possible.

The GRU was trained to use the preceding four measurements to forecast the next two log-volume measurements. Recorded inputs include log volume, chemotherapy indicator, time gap, and optional absolute time.

These results use preclinical xenograft measurements, not human clinical outcomes. They do not establish clinical utility or patient-level predictive performance. The implemented features do not include yeast growth, glucose, lactate, oxygen, or direct Warburg-effect measurements.
