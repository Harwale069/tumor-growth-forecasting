# Aim experiment application

This project uses [Aim](https://github.com/aimhubio/aim), an established open-source experiment-tracking application, as its visual experiment explorer. MLflow remains the authoritative experiment and artifact store. Aim receives a separate copy of MLflow runs in its own persistent repository.

## Why Aim

Aim provides native metric explorers, run grouping, aggregation, parameter-aware filtering, scatter plots, and parallel-coordinate comparisons. This is a standard application interface rather than a project-specific dashboard.

The comparison categories are deliberately separate:

- **Neural sequence architecture:** GRU (currently the only deep recurrent architecture implemented).
- **Classical reference baselines:** Gompertz, persistence, and exponential extrapolation.

The classical methods are useful sanity checks; they cannot establish that GRU is the best neural architecture. A fair neural comparison requires GRU, LSTM, and vanilla RNN on identical experiment-held-out splits, input windows, forecast horizons, preprocessing, and comparable tuning budgets.

## Deployment

The DL380 deployment is managed through the private operations repository. The application binds to the home LAN interface on port 43800, and uses persistent data under `/home/harwale/aim/tumor-growth/.aim`.

The Docker image is built from `aim/Dockerfile`. It uses the official Aim application and a small compatibility shim for Aim 3.29.1's legacy MLflow client call.

## MLflow import

`aim/import_mlflow.py` copies MLflow run names, readable experiment names, status, parameters, user tags, and full metric histories into Aim. It explicitly closes each Aim run and skips MLflow run IDs already present, so repeated runs are incremental.

The import is one-way and does not modify or delete MLflow runs. MLflow remains the source of truth for artifacts; this importer does not duplicate or relocate them. Aim and MLflow run inventories are compared before the application is deployed.

## Research reporting rules

- Keep historical combined-dataset scores labelled as historical; they are not fresh results on the public breast-only data.
- The PDXE-derived row-level data are not redistributed pending clarification of reuse rights.
- The project uses preclinical xenograft measurements. Results do not establish clinical prediction accuracy or utility in humans.
