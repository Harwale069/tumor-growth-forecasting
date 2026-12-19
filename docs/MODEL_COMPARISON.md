# Model comparison: keep baselines and architectures separate

The project currently contains one deep recurrent neural architecture: a GRU. Gompertz growth, persistence (last observation carried forward), and exponential extrapolation are classical reference baselines.

These baselines answer a useful question: does the neural sequence model add predictive value over simple reference methods? They do **not** answer whether GRU is the best neural architecture. Describing the GRU as the overall winner over these references would obscure that distinction.

## Recommended comparison structure

### Classical reference baselines
Keep Gompertz, persistence, and exponential extrapolation as sanity checks. They should use the same held-out observations and forecast horizon as the neural models wherever possible.

### Neural sequence architectures
The next controlled architecture study should include:
- GRU
- LSTM
- Vanilla recurrent neural network
- Optionally a temporal convolutional network or compact attention model if the sample size supports it

All models should receive the same input history, treatment indicators, time-gap / time features, preprocessing, training/validation/test group assignments, and forecast horizon.

### Evaluation protocol
Prefer experiment-independent test groups. Tune on training/validation data only; do not select models using the final held-out experiments. Use comparable tuning budgets and record random seeds. Report:
- RMSE in log tumor-volume space for each forecast step
- Aggregate and per-experiment error distributions
- Performance by treatment/cohort where sample sizes permit
- Calibration or uncertainty intervals where supported
- Training time and parameter count as secondary context

A single average RMSE is not enough to establish general superiority. Series from the same experiment may be correlated, so random mouse-level splits can overstate generalization.

## Historical result caveat

The archived baseline table in results/BASELINE_RESULTS.md comes from earlier combined-data experiments that included PDXE observations. The public repository currently includes the breast-only dataset; the PDXE-derived rows are not redistributed pending licence clarification. The archived scores are historical context and cannot be reproduced from breast_long.csv alone.

The dataset and models are preclinical xenograft research. These results do not establish prediction accuracy or clinical utility in humans.
