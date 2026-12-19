"""Convert the Mastri/Benzekry/Ebos breast xenograft workbook to long CSV.

Expected workbook: data/ebos_data_breast.xlsx (or BREAST_XENOGRAFT_XLSX).
Output: breast_long.csv with id,t,v,chemo,rad,group columns.
"""
import os
from pathlib import Path

import pandas as pd

source = Path(os.environ.get(
    "BREAST_XENOGRAFT_XLSX",
    Path(__file__).resolve().parent.parent / "data" / "ebos_data_breast.xlsx",
))
if not source.is_file():
    raise FileNotFoundError(
        f"Breast xenograft workbook not found at {source}. "
        "Download it from Zenodo DOI 10.5281/zenodo.10607753."
    )

data = pd.read_excel(source, header=None)
rows, days, experiment = [], None, None

for i in range(len(data)):
    row = data.iloc[i]
    if isinstance(row[1], str) and row[1].strip().lower().startswith("days post"):
        days = [
            (column, float(row[column]))
            for column in range(11, 36)
            if pd.notna(row[column]) and not isinstance(row[column], str)
        ]
        experiment = str(row[0]).strip() if pd.notna(row[0]) else experiment
        continue

    if days is None or pd.isna(row[10]) or not isinstance(row[1], str):
        continue

    group = row[1].strip()
    mouse = f"{experiment}|{str(row[10]).strip()}"
    treated = int(not group.lower().startswith("vehicle"))
    for column, day in days:
        volume = row[column]
        if pd.notna(volume) and not isinstance(volume, str) and volume > 0:
            rows.append((mouse, day, float(volume), treated, 0, group))

out = pd.DataFrame(rows, columns=["id", "t", "v", "chemo", "rad", "group"])
out = out.drop_duplicates(["id", "t"])
out.to_csv("breast_long.csv", index=False)
counts = out.groupby("id").size()

if out.empty:
    raise RuntimeError("No breast xenograft measurements were parsed")

print(
    "mice:", out.id.nunique(),
    "rows:", len(out),
    "| measurements per mouse: min", counts.min(),
    "median", int(counts.median()),
    "max", counts.max(),
)
print(
    "treated mice:", out[out.chemo == 1].id.nunique(),
    "| vehicle:", out[out.chemo == 0].id.nunique(),
)
print("experiments:", out.id.str.split("|").str[0].value_counts().to_dict())
print(out.group.value_counts().head(8).to_dict())
