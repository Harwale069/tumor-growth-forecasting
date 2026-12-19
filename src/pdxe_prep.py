"""Prepare a local Xeva/PDXE TSV export into long-format measurements.

This script expects a source-data folder (default: ./pdxe) containing
experiment_measurements.tsv and model.tsv. It creates pdxe_long.csv and
combines it with combined_long.csv into combined2_long.csv.

The source record is Zenodo DOI 10.5281/zenodo.19354439. Review its current
data-use policy and permissions before using or redistributing these files.
"""
import os
from pathlib import Path

import pandas as pd

source_dir = Path(os.environ.get("PDXE_DIR", "pdxe"))
measurements_path = source_dir / "experiment_measurements.tsv"
models_path = source_dir / "model.tsv"
base_path = Path(os.environ.get("BASE_CSV", "combined_long.csv"))
output_path = Path(os.environ.get("PDXE_OUTPUT_CSV", "pdxe_long.csv"))
combined_path = Path(os.environ.get("COMBINED_OUTPUT_CSV", "combined2_long.csv"))

for path in (measurements_path, models_path, base_path):
    if not path.is_file():
        raise FileNotFoundError(f"Required input file is missing: {path}")

measurements = pd.read_csv(
    measurements_path,
    sep="\t",
    usecols=["model.id", "time", "volume"],
)
models = pd.read_csv(
    models_path,
    sep="\t",
    usecols=["model.id", "tissue", "tissue.name", "drug"],
)
print(
    "measurement rows:", len(measurements),
    "| models in measurements:", measurements["model.id"].nunique(),
    "| models in model.tsv:", len(models),
)
print("tissue counts (models):", models.tissue.value_counts().to_dict())
print("top drug values:", models.drug.value_counts().head(12).to_dict())

measurements = measurements.dropna(subset=["time", "volume"])
measurements = measurements[measurements.volume > 0]
data = measurements.merge(models, on="model.id", how="inner")

untreated = data.drug.astype(str).str.lower().str.contains(
    "untreated|control|uned|vehicle|none|^nan$",
    regex=True,
)
data["chemo"] = (~untreated).astype(int)
data["rad"] = 0

out = pd.DataFrame({
    "id": "PDXE-" + data.tissue.astype(str) + "|" + data["model.id"].astype(str),
    "t": data.time,
    "v": data.volume,
    "chemo": data.chemo,
    "rad": data.rad,
    "group": data.drug.astype(str),
})
out = out.drop_duplicates(["id", "t"]).sort_values(["id", "t"])
counts = out.groupby("id").size()
keep = counts[counts >= 6].index
out = out[out.id.isin(keep)]
out.to_csv(output_path, index=False)

print(
    "\nPDXE long: mice/arms", out.id.nunique(),
    "rows", len(out),
    "| per-mouse min/median/max",
    counts[keep].min(), int(counts[keep].median()), counts[keep].max(),
)
print(
    "treated arms:", out[out.chemo == 1].id.nunique(),
    "untreated:", out[out.chemo == 0].id.nunique(),
)
print(
    "volume mm3 min/median/max:",
    round(out.v.min(), 1), round(out.v.median(), 1), round(out.v.max(), 1),
    "| day range", out.t.min(), out.t.max(),
)
print("arms per cancer type:", out.groupby(out.id.str.split("|").str[0]).id.nunique().to_dict())

base = pd.read_csv(base_path)
required = ["id", "t", "v", "chemo", "rad", "group"]
if list(base.columns) != required:
    raise ValueError(f"{base_path} must have columns in this order: {required}")
pd.concat([base, out[base.columns]], ignore_index=True).to_csv(combined_path, index=False)
combined = pd.read_csv(combined_path)
print("\nCOMBINED2: mice", combined.id.nunique(), "rows", len(combined))
