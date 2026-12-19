"""Compatibility bridge for Aim 3.29.1's MLflow converter.

MLflow 2.0+ replaced MlflowClient.list_experiments() with
MlflowClient.search_experiments(). Aim 3.29.1's built-in MLflow converter
still calls the former. This shim restores the old method name as an alias
without changing the MLflow server or its data.
"""
from mlflow.tracking.client import MlflowClient

if not hasattr(MlflowClient, "list_experiments"):
    def _list_experiments(self, *args, **kwargs):
        return self.search_experiments(*args, **kwargs)

    MlflowClient.list_experiments = _list_experiments
