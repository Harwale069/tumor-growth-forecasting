# Aim experiment application

This project uses [Aim](https://github.com/aimhubio/aim), an established open-source ML experiment tracking application, as its visual experiment explorer. MLflow remains the authoritative experiment/artifact store. Aim receives a separate converted copy of existing MLflow runs.

## Why Aim

Aim provides native metric explorers, run grouping, aggregation, parameter-aware filtering, scatter plots, and parallel-coordinate comparisons. The project has one neural sequence architecture (GRU) plus classical reference baselines; these must remain separate comparison categories.

## Local deployment

Build with Docker:

```bash
docker build -f aim/Dockerfile -t tumor-growth-aim .
```

Create an Aim repository and import existing MLflow runs:

```bash
mkdir -p aim-data
docker run --rm --network host -v "$PWD/aim-data:/aimdata" -w /aimdata tumor-growth-aim init
docker run --rm --network host -v "$PWD/aim-data:/aimdata" -w /aimdata tumor-growth-aim convert mlflow --tracking_uri http://127.0.0.1:5000
```

Run the application:

```bash
docker run -d --name tumor-growth-aim --network host \
  -v "$PWD/aim-data:/aimdata" \
  tumor-growth-aim up --host 192.168.1.26 --port 43800 --repo /aimdata
```

The deployment's incremental importer copies MLflow run names, experiment metadata, parameters, tags, status, and full metric histories into Aim's own repository. It explicitly finalizes each Aim run and skips MLflow run IDs that are already present. Artifacts remain in MLflow and are not duplicated by this metadata/metric import. This keeps the import bounded and preserves MLflow as the artifact source of truth.

## Research reporting rules

- GRU is the current deep recurrent neural architecture.
- Gompertz, persistence, and exponential extrapolation are classical sanity-check baselines.
- Do not infer neural-architecture superiority until GRU, LSTM, and vanilla RNN have been evaluated on identical held-out experiment groups, input windows, forecast horizons, preprocessing, and comparable tuning budgets.
- Historical aggregate values from the combined dataset are not fresh results on the public breast-only data.
