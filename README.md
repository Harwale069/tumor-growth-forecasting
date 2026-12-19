# Tumor growth forecasting

Research code for forecasting **preclinical xenograft tumor-volume trajectories** using a gated recurrent unit (GRU), evaluated against Gompertz growth, persistence, and exponential extrapolation baselines.

This repository contains the training/preprocessing programs and documentation of the data sources and evaluation. It is not a clinical prediction model.

## Contents

- `src/train2.py` — GRU training/evaluation. Uses the preceding four measurements to forecast the next two.
- `src/prep_data.py` — converts the breast xenograft workbook to long-format measurements.
- `src/pdxe_prep.py` — preprocessing for separately obtained Xeva/PDXE source files. Those files are not redistributed here.
- `src/combine.py` — combines prepared source datasets where the user has the necessary source files.
- `src/overnight2.py` — adaptive hyperparameter and ensemble search; this public copy removes machine-specific paths and service-management side effects.
- `src/import_to_mlflow.py` — imports historical result JSONs into MLflow and logs the JSON files as artifacts.
- `breast_long.csv` — generated breast-only training table (2,185 measurements, 221 mouse series, 8 experiment groups).
- `results/BASELINE_RESULTS.md` — previously recorded aggregate comparison.
- `data/PROVENANCE.md` — dataset sources, attribution, and redistribution limits.

## Dataset access and terms

The breast xenograft workbook `data/ebos_data_breast.xlsx` is included. It comes from Zenodo record [10.5281/zenodo.10607753](https://doi.org/10.5281/zenodo.10607753), which lists **CC BY 4.0**. The published file checksum was verified against the source record. Cite the dataset authors, link to the licence, and indicate changes.

The included `breast_long.csv` is a derived table from the CC BY 4.0 workbook; it contains only breast xenograft rows. The Xeva/PDXE data source is [Zenodo record 10.5281/zenodo.19354439](https://doi.org/10.5281/zenodo.19354439). Its record description contains a data-use policy and citation instructions but does not show a clear reuse licence in its current metadata. It is therefore not included; obtain it from the source and clarify reuse terms before redistributing or publishing derived files.

**No raw PDXE or row-level combined dataset is published here.** The local aggregate sizes and result metrics below are documentation only.

## Quick start

Install dependencies from `requirements.txt`, then run from the repository root. The prepared breast-only CSV is included; rerun the preprocessing script to regenerate it:

```bash
python src/train2.py --csv breast_long.csv --mode exp --base 1
# Optional: regenerate breast_long.csv from the included workbook
python src/prep_data.py
```

For the historical combined-data experiment, obtain the required PDXE data under its applicable terms, prepare the files expected by `src/pdxe_prep.py`, and follow the source provenance instructions. That combined dataset is deliberately not bundled.

For MLflow import, set `MLFLOW_TRACKING_URI` (defaults to `http://127.0.0.1:5000`) and run the importer from the project directory containing the result JSON folders.

## Results and limitations

The previously recorded aggregate log-volume RMSE values are summarized in [results/BASELINE_RESULTS.md](results/BASELINE_RESULTS.md). The held-out group/experiment evaluation is the more conservative of the two reported settings; random model-level splits had substantial overlap between related series in an earlier leakage audit.

These results are exploratory and based on preclinical xenograft data. They do not establish prediction accuracy in patients, clinical utility, or generalization to human tumors. This code does not contain yeast growth, glucose, lactate, oxygen, or direct Warburg-effect measurements.

## Code licensing

The repository is public, but **no software licence has been selected for the project source code**. Public visibility is not a grant of reuse rights. The breast dataset remains under its separate CC BY 4.0 licence; see [data/PROVENANCE.md](data/PROVENANCE.md).


## Research tracking application

The research server uses [Aim](https://github.com/aimhubio/aim), a dedicated open-source experiment-tracking application, as its visual research interface. It imports a separate copy of MLflow experiment runs into Aim. MLflow remains the source of truth for original runs and artifacts.

The DL380 deployment definition and compatibility shim are maintained in the private operations repository. The home-network Aim UI is served on port 43800.

The model comparison keeps two distinct categories:
- **Neural sequence architecture:** GRU (currently the only deep recurrent model implemented).
- **Classical reference baselines:** Gompertz, persistence, and exponential extrapolation.

Those classical references check whether the neural model improves on simple forecasting rules; they do not establish that GRU is the best neural architecture. A fair neural comparison requires GRU, LSTM, and vanilla RNN on identical experiment-held-out splits, input windows, horizons, preprocessing, and comparable tuning budgets. See [docs/MODEL_COMPARISON.md](docs/MODEL_COMPARISON.md).

Archived historical combined-data scores are not fresh results on the public breast-only dataset. PDXE-derived rows are not included pending clarification of reuse rights.
