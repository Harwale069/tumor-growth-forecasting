"""Combine prepared long-format data sources into combined_long.csv.

Provide one or more input CSVs through COMBINE_INPUTS, separated by commas.
The default combines breast_long.csv with optional additional_long.csv.
"""
import os
from pathlib import Path

import pandas as pd

inputs = [
    Path(part.strip())
    for part in os.environ.get(
        "COMBINE_INPUTS", "breast_long.csv,additional_long.csv"
    ).split(",")
    if part.strip()
]
frames = []
required = ["id", "t", "v", "chemo", "rad", "group"]

for path in inputs:
    if not path.is_file():
        if path.name == "additional_long.csv":
            continue
        raise FileNotFoundError(f"Input dataset not found: {path}")
    frame = pd.read_csv(path)
    if list(frame.columns) != required:
        raise ValueError(f"{path} must have columns in this order: {required}")
    frames.append(frame)

if not frames:
    raise RuntimeError("No input datasets were found")

combined = pd.concat(frames, ignore_index=True)
combined = combined.drop_duplicates(["id", "t"]).sort_values(["id", "t"])
output = Path(os.environ.get("COMBINED_OUTPUT_CSV", "combined_long.csv"))
combined.to_csv(output, index=False)
print(
    f"wrote={output} rows={len(combined)} series={combined.id.nunique()} "
    f"source_files={len(frames)}"
)
