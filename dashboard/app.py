from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

import mlflow
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from mlflow.tracking import MlflowClient

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = Path(os.environ.get("TUMOR_DATA_CSV", ROOT / "breast_long.csv"))
TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")

st.set_page_config(page_title="Tumor Research Lab", page_icon="🧬", layout="wide")
st.markdown("""
<style>
.block-container {max-width: 1500px; padding-top: 1.4rem;}
[data-testid="stMetric"] {background: rgba(120,130,150,.08); padding: 12px 15px; border-radius: 12px;}
.scope-note {border-left: 3px solid #d69b36; padding: .75rem 1rem; background: rgba(214,155,54,.08); border-radius: 4px;}
</style>
""", unsafe_allow_html=True)


def suffix_metric(metrics: dict, suffix: str):
    matches = [(k, float(v)) for k, v in metrics.items() if k.lower().endswith(suffix.lower())]
    if not matches:
        return None
    matches.sort(key=lambda item: (0 if item[0].lower().startswith("exp_") else
                                   1 if item[0].lower().startswith("mouse_") else 2, item[0]))
    return matches[0][1]


@st.cache_data(ttl=20, show_spinner=False)
def load_runs(uri: str):
    client = MlflowClient(tracking_uri=uri)
    records = []
    for experiment in client.search_experiments():
        found = client.search_runs(
            experiment_ids=[experiment.experiment_id],
            max_results=500,
            order_by=["attributes.start_time DESC"],
        )
        for run in found:
            info, data = run.info, run.data
            tags, metrics = data.tags or {}, data.metrics or {}
            records.append({
                "run_id": info.run_id,
                "name": tags.get("mlflow.runName", info.run_name or info.run_id[:8]),
                "experiment": experiment.name,
                "status": info.status,
                "started": datetime.fromtimestamp(info.start_time / 1000, timezone.utc),
                "stage": tags.get("stage", tags.get("run_stage", "Legacy / not tagged")),
                "split": tags.get("evaluation_split", "Not recorded"),
                "dataset": tags.get("dataset_name", "Not recorded"),
                "gru_exp": metrics.get("exp_GRU_rmse_mean", suffix_metric(metrics, "GRU_test_rmse_mean")),
                "gru_mouse": metrics.get("mouse_GRU_rmse_mean"),
                "gompertz_exp": metrics.get("exp_Gompertz_rmse_mean"),
                "persistence_exp": metrics.get("exp_Persistence_rmse_mean"),
                "exponential_exp": metrics.get("exp_Exponential_rmse_mean"),
                "metrics": metrics,
            })
    records.sort(key=lambda row: row["started"], reverse=True)
    return records


def find_artifact(client: MlflowClient, run_id: str, prefix: str = ""):
    for artifact in client.list_artifacts(run_id, prefix):
        if artifact.is_dir:
            found = find_artifact(client, run_id, artifact.path)
            if found:
                return found
        elif artifact.path.endswith("predictions.csv"):
            return artifact.path
    return None


st.title("🧬 Tumor Research Lab")
st.caption("Preclinical xenograft forecasting · experiment tracking and model diagnostics")
try:
    runs = load_runs(TRACKING_URI)
except Exception as exc:
    runs = []
    st.error(f"MLflow connection failed at {TRACKING_URI}: {exc}")

finished = [r for r in runs if r["status"] == "FINISHED"]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Tracked runs", len(runs))
c2.metric("Completed runs", len(finished))
c3.metric("Experiments", len({r["experiment"] for r in runs}))
c4.metric("Datasets tagged", len({r["dataset"] for r in runs if r["dataset"] != "Not recorded"}))

st.markdown(
    '<div class="scope-note"><b>Comparison rule:</b> GRU is currently the only deep recurrent architecture in this project. '
    'Gompertz, persistence, and exponential extrapolation are classical reference baselines—not peer neural architectures. '
    'They test whether the neural model adds value over simple forecasting rules; they cannot establish that GRU is the best '
    'deep-learning architecture. That requires a controlled comparison with LSTM, vanilla RNN, and other sequence models.</div>',
    unsafe_allow_html=True,
)

st.divider()
st.subheader("Experiment explorer")
f1, f2, f3 = st.columns([1, 1, 1])
experiments = sorted({r["experiment"] for r in runs})
with f1:
    experiment_choice = st.selectbox("Experiment", ["All", *experiments])
with f2:
    status_choice = st.selectbox("Run status", ["All", "FINISHED", "FAILED", "RUNNING"])
with f3:
    split_choice = st.selectbox("Evaluation split", ["All", *sorted({r["split"] for r in runs})])

visible = [r for r in runs
           if (experiment_choice == "All" or r["experiment"] == experiment_choice)
           and (status_choice == "All" or r["status"] == status_choice)
           and (split_choice == "All" or r["split"] == split_choice)]
table = pd.DataFrame([{
    "Run": r["name"], "Experiment": r["experiment"], "Status": r["status"],
    "Stage": r["stage"], "Split": r["split"], "Dataset": r["dataset"],
    "GRU held-out RMSE": r["gru_exp"],
    "Started (UTC)": r["started"].strftime("%Y-%m-%d %H:%M"),
    "Run ID": r["run_id"][:10],
} for r in visible])
st.dataframe(table, use_container_width=True, hide_index=True)

if visible:
    labels = {f'{r["name"]} · {r["started"].strftime("%Y-%m-%d %H:%M")} · {r["run_id"][:8]}': r for r in visible}
    chosen = st.selectbox("Inspect run details", list(labels))
    selected = labels[chosen]
    x1, x2, x3, x4 = st.columns(4)
    x1.metric("GRU experiment RMSE", "—" if selected["gru_exp"] is None else f'{selected["gru_exp"]:.4f}')
    x2.metric("GRU mouse-split RMSE", "—" if selected["gru_mouse"] is None else f'{selected["gru_mouse"]:.4f}')
    x3.metric("Evaluation split", selected["split"])
    x4.metric("Dataset", selected["dataset"])
    with st.expander("Parameters, tags and logged metrics"):
        client = MlflowClient(tracking_uri=TRACKING_URI)
        detail = client.get_run(selected["run_id"])
        st.json({"parameters": detail.data.params, "tags": detail.data.tags, "metrics": detail.data.metrics})

    try:
        client = MlflowClient(tracking_uri=TRACKING_URI)
        prediction_path = find_artifact(client, selected["run_id"])
        if prediction_path:
            local_path = client.download_artifacts(selected["run_id"], prediction_path)
            predictions = pd.read_csv(local_path)
            prediction_columns = [c for c in predictions.columns if c.endswith("_pred_log_volume")]
            if "actual_log_volume" in predictions.columns and prediction_columns:
                model_choice = st.selectbox("Prediction series", prediction_columns)
                x_axis = "target_time" if "target_time" in predictions.columns else "forecast_step"
                if x_axis not in predictions.columns:
                    predictions = predictions.reset_index().rename(columns={"index": "forecast_step"})
                plot = go.Figure()
                plot.add_trace(go.Scatter(x=predictions[x_axis], y=predictions["actual_log_volume"], mode="markers", name="Observed"))
                plot.add_trace(go.Scatter(x=predictions[x_axis], y=predictions[model_choice], mode="markers", name="Predicted"))
                plot.update_layout(height=430, xaxis_title="Forecast time / step", yaxis_title="Log tumor volume")
                st.plotly_chart(plot, use_container_width=True)
            else:
                st.info("Prediction artifact found, but the dashboard does not recognize its schema.")
        else:
            st.info("This run has no per-observation predictions CSV. Aggregate RMSE cannot be turned into an observed-versus-predicted curve.")
    except Exception as exc:
        st.warning(f"Artifact inspection failed: {exc}")
else:
    st.info("No runs match these filters. Completed training runs will appear here once they are logged to MLflow.")

st.divider()
st.subheader("Observed tumor growth")
if DATA_PATH.is_file():
    try:
        data = pd.read_csv(DATA_PATH)
        if not {"id", "t", "v"}.issubset(data.columns):
            st.warning("Dataset needs id, t, and v columns for the trajectory explorer.")
        else:
            groups = sorted(data["group"].dropna().astype(str).unique()) if "group" in data.columns else []
            g1, g2 = st.columns([1, 2])
            with g1:
                group_choice = st.selectbox("Cohort / treatment", ["All groups", *groups])
                subset = data if group_choice == "All groups" or "group" not in data else data[data["group"].astype(str) == group_choice]
                ids = sorted(subset["id"].astype(str).unique())
                series_choice = st.selectbox("Mouse series", ["Up to 80 series", *ids])
            with g2:
                if series_choice == "Up to 80 series":
                    sample = subset[subset["id"].astype(str).isin(ids[:80])]
                    chart = px.line(sample, x="t", y="v", color="id", title="Observed tumor-growth trajectories", labels={"t": "Time", "v": "Tumor volume", "id": "Series"})
                    chart.update_layout(height=480, showlegend=False)
                else:
                    sample = subset[subset["id"].astype(str) == series_choice].sort_values("t")
                    chart = px.line(sample, x="t", y="v", markers=True, title=f"Observed trajectory · {series_choice}", labels={"t": "Time", "v": "Tumor volume"})
                    chart.update_layout(height=480)
                st.plotly_chart(chart, use_container_width=True)
            if "group" in data.columns:
                summary = data.groupby(["group", "t"], as_index=False).agg(
                    median_volume=("v", "median"),
                    q25=("v", lambda values: values.quantile(.25)),
                    q75=("v", lambda values: values.quantile(.75)),
                )
                summary = summary if group_choice == "All groups" else summary[summary["group"] == group_choice]
                band = go.Figure()
                for group, frame in summary.groupby("group"):
                    band.add_trace(go.Scatter(x=frame["t"], y=frame["q75"], mode="lines", line={"width": 0}, showlegend=False, hoverinfo="skip"))
                    band.add_trace(go.Scatter(x=frame["t"], y=frame["q25"], mode="lines", line={"width": 0}, fill="tonexty", name=f"{group} interquartile range"))
                    band.add_trace(go.Scatter(x=frame["t"], y=frame["median_volume"], mode="lines", name=f"{group} median"))
                band.update_layout(title="Observed cohort medians and interquartile ranges", xaxis_title="Time", yaxis_title="Tumor volume", height=430)
                st.plotly_chart(band, use_container_width=True)
            st.caption(f"{len(data):,} observed measurements across {data['id'].nunique():,} series. These are data observations, not model forecasts.")
    except Exception as exc:
        st.warning(f"Could not read {DATA_PATH}: {exc}")
else:
    st.info(f"Dataset not found at {DATA_PATH}. Set TUMOR_DATA_CSV to show observed trajectories.")

st.divider()
st.subheader("Archived historical reference results")
st.caption("Earlier combined-dataset scores. These are historical documentation, not newly reproduced breast-only runs.")
legacy = pd.DataFrame([
    {"Evaluation": "Random model split", "Model": "GRU", "RMSE": .2315, "Role": "Neural sequence model"},
    {"Evaluation": "Random model split", "Model": "Gompertz", "RMSE": .2643, "Role": "Classical reference"},
    {"Evaluation": "Random model split", "Model": "Persistence", "RMSE": .2584, "Role": "Classical reference"},
    {"Evaluation": "Random model split", "Model": "Exponential", "RMSE": .5689, "Role": "Classical reference"},
    {"Evaluation": "Held-out group split", "Model": "GRU", "RMSE": .2614, "Role": "Neural sequence model"},
    {"Evaluation": "Held-out group split", "Model": "Gompertz", "RMSE": .3008, "Role": "Classical reference"},
    {"Evaluation": "Held-out group split", "Model": "Persistence", "RMSE": .3224, "Role": "Classical reference"},
    {"Evaluation": "Held-out group split", "Model": "Exponential", "RMSE": .4627, "Role": "Classical reference"},
])
fig = px.bar(legacy, x="Model", y="RMSE", color="Role", facet_col="Evaluation", barmode="group",
             title="Historical forecast reference scores · lower is better")
fig.update_layout(height=430)
st.plotly_chart(fig, use_container_width=True)
st.warning("The GRU is compared here with simple classical reference methods, not alternative deep-learning models. These historical scores came from a combined dataset that included PDXE observations; the public breast-only dataset cannot reproduce them.")

with st.expander("Methodology: what a fair architecture comparison requires"):
    st.markdown("""
    **Current model groups**
    - **Neural sequence model:** GRU. It is currently the only deep recurrent architecture implemented.
    - **Classical reference baselines:** Gompertz growth, persistence, and exponential extrapolation. These are useful sanity checks, not architecture peers.

    **Next controlled neural benchmark**
    1. Compare GRU, LSTM, and vanilla RNN (then consider temporal convolution or attention).
    2. Freeze identical experiment-held-out splits for every model.
    3. Give each model identical historical inputs, treatment features, time features, and forecast horizon.
    4. Apply the same preprocessing and leakage controls, with comparable tuning budgets.
    5. Report per-step error, experiment-level variability, and cohort-specific performance—not only one aggregate score.

    RMSE is calculated in log tumor-volume space. Lower is better only when the dataset and evaluation protocol are the same. The public dataset contains breast xenograft data; PDXE data are excluded pending reuse-rights clarification. None of these results establish clinical performance in patients.
    """)

st.caption(f"MLflow: {TRACKING_URI} · Run list refresh: 20 seconds")
