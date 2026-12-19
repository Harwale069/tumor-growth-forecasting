# Source programs

All commands below should be run from the repository root.

- `prep_data.py`: prepares the CC BY 4.0 breast workbook from `data/ebos_data_breast.xlsx`, producing `breast_long.csv`.
- `combine.py`: combines prepared input CSVs into `combined_long.csv`. Override the default inputs with `COMBINE_INPUTS`.
- `pdxe_prep.py`: processes a separately obtained PDXE TSV export and joins it to `combined_long.csv`, producing `combined2_long.csv`. See `data/PROVENANCE.md` before using PDXE.
- `train2.py`: GRU model with random model-level (`--mode mouse`) or held-out experiment (`--mode exp`) evaluation. `--base 1` also evaluates Gompertz, persistence, and exponential baselines.
- `overnight2.py`: adaptive configuration and ensemble-size search. It expects the previous grid-search configuration JSON, and a prepared `combined2_long.csv`.
- `import_to_mlflow.py`: imports historical JSON results into MLflow. Set `MLFLOW_TRACKING_URI` and `MLFLOW_EXPERIMENT_NAME` as required.

The server-specific launch/service scripts were deliberately not copied. The portable `overnight2.py` does not manage system services, change file ownership, or power off a host.
