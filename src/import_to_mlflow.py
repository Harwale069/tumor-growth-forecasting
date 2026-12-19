"""Import historical experiment summaries and their JSON files into MLflow."""
import glob
import json
import os
from pathlib import Path

import mlflow

mlflow.set_tracking_uri(
    os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
)
mlflow.set_experiment(
    os.environ.get("MLFLOW_EXPERIMENT_NAME", "tumor-growth-forecast")
)


def log_metrics(values, prefix=""):
    for model, item in values.items():
        if not isinstance(item, dict) or "mean" not in item:
            continue
        name = model.replace(" ", "_")
        mlflow.log_metric(f"{prefix}{name}_rmse_mean", float(item["mean"]))
        if "std" in item:
            mlflow.log_metric(f"{prefix}{name}_rmse_std", float(item["std"]))
        for step, value in enumerate(item.get("per_step", []), start=1):
            mlflow.log_metric(f"{prefix}{name}_rmse_step{step}", float(value))


def import_json(path, stage):
    with open(path, encoding="utf-8") as handle:
        payload = json.load(handle)

    with mlflow.start_run(run_name=Path(path).stem):
        mlflow.set_tag("stage", stage)
        params = {
            str(key): str(value)
            for key, value in payload.get("cfg", {}).items()
            if key != "out" and value is not None
        }
        if "ens" in payload:
            params["ens"] = str(payload["ens"])
        if params:
            mlflow.log_params(params)

        for split in ("mouse", "exp"):
            if isinstance(payload.get(split), dict):
                log_metrics(payload[split], prefix=f"{split}_")

        if isinstance(payload.get("res"), dict):
            log_metrics(payload["res"])
        elif "cfg" not in payload:
            log_metrics(payload)

        mlflow.log_artifact(path, artifact_path="source-results")
        mlflow.log_artifact(__file__, artifact_path="source-code")


count = 0
for path in sorted(glob.glob("grid/*.json")):
    import_json(path, "grid_search")
    count += 1

for path, stage in (
    ("overnight/FINAL.json", "final"),
    ("overnight2/FINAL.json", "final"),
    ("results_real.json", "baseline_comparison"),
):
    if os.path.isfile(path):
        import_json(path, stage)
        count += 1

print(f"imported_runs={count}")
print(f"tracking_uri={mlflow.get_tracking_uri()}")
