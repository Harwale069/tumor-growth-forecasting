"""Import MLflow runs into a separate Aim repository.

MLflow remains the source of truth. This adapter copies run metadata and metric
histories into Aim; it deliberately does not download or duplicate artifacts.
Each Aim run is explicitly closed so its metadata is finalized in the repository.
Repeated executions are incremental and skip MLflow run IDs already imported.
"""
from __future__ import annotations

import os
import sys
from typing import Any

from aim import Repo, Run
from mlflow.entities import ViewType
from mlflow.tracking import MlflowClient

TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
AIM_REPO_PATH = os.environ.get("AIM_REPO_PATH", "/aimdata")


def existing_mlflow_ids(repo: Repo) -> set[str]:
    imported: set[str] = set()
    for mapped_run in repo.structured_db.runs():
        aim_run = Run(mapped_run.hash, repo=repo, read_only=True)
        try:
            value = aim_run["mlflow_run_id"]
        except (KeyError, TypeError, AttributeError):
            continue
        # Read-only Aim Run handles do not own a writable RunTracker and must
        # not be closed through the writer cleanup path.
        if isinstance(value, str) and value:
            imported.add(value)
    return imported


def run_pages(client: MlflowClient, experiment_id: str):
    token = None
    while True:
        page = client.search_runs(
            experiment_ids=[experiment_id],
            run_view_type=ViewType.ALL,
            max_results=1000,
            page_token=token,
        )
        for run in page:
            yield run
        token = page.token
        if not token:
            break


def copy_run(client: MlflowClient, repo: Repo, experiment: Any, source_run: Any) -> None:
    info = source_run.info
    data = source_run.data
    run_name = data.tags.get("mlflow.runName") or info.run_id[:12]

    aim_run = Run(
        repo=repo,
        system_tracking_interval=None,
        log_system_params=False,
        capture_terminal_logs=False,
        experiment=str(experiment.experiment_id),
    )
    try:
        aim_run.name = str(run_name)
        note = data.tags.get("mlflow.note.content")
        if note:
            aim_run.description = note

        aim_run["mlflow_run_id"] = info.run_id
        aim_run["mlflow_run_name"] = str(run_name)
        aim_run["mlflow_experiment_id"] = str(experiment.experiment_id)
        aim_run["mlflow_experiment_name"] = str(experiment.name)
        aim_run["mlflow_status"] = str(info.status)
        aim_run["mlflow_tracking_uri"] = TRACKING_URI
        aim_run["params"] = {str(k): str(v) for k, v in data.params.items()}
        aim_run["tags"] = {
            str(k): str(v)
            for k, v in data.tags.items()
            if not k.startswith("mlflow.")
        }

        # Keep all recorded metric history, not merely the final summary value.
        for metric_name in data.metrics:
            history = client.get_metric_history(info.run_id, metric_name)
            if history:
                for point in history:
                    aim_run.track(
                        float(point.value),
                        step=int(point.step),
                        name=str(metric_name),
                        context={"source": "mlflow", "metric": str(metric_name)},
                    )
            else:
                aim_run.track(
                    float(data.metrics[metric_name]),
                    step=0,
                    name=str(metric_name),
                    context={"source": "mlflow", "metric": str(metric_name)},
                )
    finally:
        # Aim writes chunk metadata on close; leaving a Run open can make the
        # imported run invisible to Repo.iter_runs() and the UI.
        aim_run.close()


def main() -> int:
    client = MlflowClient(tracking_uri=TRACKING_URI)
    repo = Repo(AIM_REPO_PATH)
    imported_ids = existing_mlflow_ids(repo)
    experiments = client.search_experiments()
    imported = 0
    skipped = 0

    print(f"mlflow_experiments={len(experiments)}", flush=True)
    for experiment in experiments:
        exp_imported = 0
        for source_run in run_pages(client, experiment.experiment_id):
            if source_run.info.run_id in imported_ids:
                skipped += 1
                continue
            copy_run(client, repo, experiment, source_run)
            imported_ids.add(source_run.info.run_id)
            imported += 1
            exp_imported += 1
        print(
            f"experiment={experiment.name!r} id={experiment.experiment_id} "
            f"new_runs={exp_imported}",
            flush=True,
        )

    final_count = len(repo.structured_db.runs())
    print(
        f"imported_this_pass={imported} skipped_existing={skipped} "
        f"aim_total_runs={final_count}",
        flush=True,
    )
    if final_count < len(imported_ids):
        print("ERROR: Aim repository run count is lower than imported run ID set.", file=sys.stderr)
        return 2
    if imported == 0 and final_count == 0:
        print("ERROR: MLflow returned no runs and Aim has no imported runs.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
