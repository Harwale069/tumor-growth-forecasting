"""Adaptive random-search and ensemble-size search for the GRU forecaster.

Environment variables:
  TUMOR_PROJECT_DIR   project root (default: parent of this src directory)
  TUMOR_OUTPUT_DIR    result directory (default: PROJECT_DIR/overnight2)
  TUMOR_PYTHON        interpreter to launch (default: current interpreter)
  TUMOR_DATA_CSV      training CSV (default: combined2_long.csv)
  TUMOR_PREVIOUS_FINAL prior grid result JSON (default: PROJECT_DIR/overnight/FINAL.json)

This portable version does not modify systemd services, file ownership, or
machine power state.
"""
import glob
import json
import os
import random
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT_DIR = Path(os.environ.get(
    "TUMOR_PROJECT_DIR",
    Path(__file__).resolve().parent.parent,
)).resolve()
D = str(PROJECT_DIR)
OUT = os.environ.get("TUMOR_OUTPUT_DIR", str(PROJECT_DIR / "overnight2"))
RUNS = f"{OUT}/runs"
PY = os.environ.get("TUMOR_PYTHON", sys.executable)
DATA_CSV = os.environ.get("TUMOR_DATA_CSV", "combined2_long.csv")
PREVIOUS_FINAL = os.environ.get(
    "TUMOR_PREVIOUS_FINAL",
    str(PROJECT_DIR / "overnight" / "FINAL.json"),
)

PAR, THREADS, TEMP_LIMIT, TOL, MAX_HOURS = 3, 2, 65, 0.005, 10
os.makedirs(RUNS, exist_ok=True)
T0 = time.time()
LOG = open(f"{OUT}/log.txt", "a", encoding="utf-8")


def log(*args):
    line = time.strftime("%m-%d %H:%M:%S ") + " ".join(str(x) for x in args)
    print(line, flush=True)
    LOG.write(line + "\n")
    LOG.flush()


def temp():
    maximum = 0
    for filename in glob.glob("/sys/class/hwmon/hwmon*/temp*_input"):
        try:
            name_path = os.path.join(os.path.dirname(filename), "name")
            if "coretemp" in open(name_path, encoding="utf-8").read():
                maximum = max(
                    maximum,
                    int(open(filename, encoding="utf-8").read()) / 1000,
                )
        except (OSError, ValueError):
            pass
    return maximum


def cool():
    while temp() > TEMP_LIMIT:
        log(f"CPU {temp():.0f}C > {TEMP_LIMIT}C, pausing 60s")
        time.sleep(60)


def args_of(cfg):
    return sum([[f"--{key}", str(value)] for key, value in cfg.items()], [])


def run(name, cfg, extra):
    path = f"{RUNS}/{name}.json"
    if not os.path.exists(path):
        cool()
        subprocess.run(
            [
                PY,
                "-W", "ignore",
                f"{D}/src/train2.py",
                *args_of(cfg),
                *extra,
                "--threads", str(THREADS),
                "--out", path,
            ],
            cwd=D,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def batch(jobs):
    with ThreadPoolExecutor(PAR) as executor:
        return list(executor.map(lambda job: run(*job), jobs))


def value(result):
    return result["res"]["_val"]["mean"]


def cfg_of(result):
    cfg = result["cfg"]
    return {
        "hidden": cfg["hidden"],
        "layers": cfg["layers"],
        "dropout": cfg["dropout"],
        "lr": cfg["lr"],
        "wd": cfg["wd"],
        "abs": cfg["abs"],
    }


BASE = [
    "--csv", DATA_CSV,
    "--seeds", "6",
    "--mode", "mouse",
    "--base", "0",
]
pool = []

with open(PREVIOUS_FINAL, encoding="utf-8") as handle:
    previous = json.load(handle)["cfg"]
result = run("prev_cfg", previous, [*BASE, "--ens", "1"])
pool.append((value(result), previous, "prev"))
best = min(item[0] for item in pool)
trajectory = [("grid(48 configs)", best)]
log(f"start: best validation error from earlier grid = {best:.4f}")

# Stage 1: random hyperparameter search.
rng = random.Random(1)
small = 0
converged_search = False
for round_number in range(1, 21):
    if (time.time() - T0) / 3600 > MAX_HOURS * 0.6:
        log("time budget for search used up")
        break

    configs = [
        {
            "hidden": rng.choice([32, 48, 64, 96, 128, 192]),
            "layers": rng.choice([1, 2, 3]),
            "dropout": rng.choice([0, .1, .2, .3]),
            "lr": round(10 ** rng.uniform(-3.5, -2.3), 5),
            "wd": round(10 ** rng.uniform(-5, -1.7), 6),
            "abs": 1,
        }
        for _ in range(12)
    ]
    results = batch([
        (f"rs{round_number}_{i}", cfg, [*BASE, "--ens", "1"])
        for i, cfg in enumerate(configs)
    ])
    for cfg, item in zip(configs, results):
        pool.append((value(item), cfg, f"rs{round_number}"))

    new_best = min(item[0] for item in pool)
    gain = (best - new_best) / best
    best = new_best
    trajectory.append((f"search round {round_number}", best))
    small = small + 1 if gain < TOL else 0
    log(f"search round {round_number}: best val {best:.4f} (gain {gain * 100:.2f}%)")
    if small >= 2:
        converged_search = True
        log("search has converged")
        break

best_cfg = min(pool, key=lambda item: item[0])[1]
log("best config:", best_cfg)

# Stage 2: increase ensemble size until improvement is below tolerance.
sizes = [1, 3, 5, 10, 20]
values = {}
converged_ensemble = False
for i in range(0, len(sizes), PAR):
    subset = sizes[i:i + PAR]
    results = batch([
        (f"ens{size}", best_cfg, [*BASE, "--ens", str(size)])
        for size in subset
    ])
    for size, item in zip(subset, results):
        values[size] = value(item)

chosen = sizes[-1]
for smaller, larger in zip(sizes, sizes[1:]):
    gain = (values[smaller] - values[larger]) / values[smaller]
    log(f"ensemble {smaller}->{larger}: gain {gain * 100:.2f}%")
    if gain < TOL:
        chosen = smaller
        converged_ensemble = True
        break

log("ensemble size chosen:", chosen)
trajectory.append((f"ensemble of {chosen}", values[chosen]))

# Stage 3: final mouse and leave-one-experiment-out evaluations.
mouse, experiment = batch([
    (
        "final_mouse",
        best_cfg,
        [
            "--csv", DATA_CSV,
            "--seeds", "10",
            "--mode", "mouse",
            "--base", "1",
            "--ens", str(chosen),
        ],
    ),
    (
        "final_exp",
        best_cfg,
        [
            "--csv", DATA_CSV,
            "--mode", "exp",
            "--base", "1",
            "--ens", str(chosen),
        ],
    ),
])


def table(result):
    names = {
        "GRU": "Neural network (GRU ensemble)",
        "Gompertz": "Gompertz growth curve",
        "Persistence": "Last value carried forward",
        "Exponential": "Exponential extrapolation",
    }
    return "\n".join(
        f"  {names[key]:34s} step1 {result['res'][key]['per_step'][0]:.3f}  "
        f"step2 {result['res'][key]['per_step'][1]:.3f}  "
        f"mean {result['res'][key]['mean']:.3f} +/- {result['res'][key]['std']:.3f}"
        for key in names
    )


hours = (time.time() - T0) / 3600
report = f"""OVERNIGHT TRAINING RESULT   ({time.strftime('%Y-%m-%d %H:%M')}, ran {hours:.1f} h)
Error = RMSE of log tumor volume. Predict next 2 measurements from the last 4.

Best settings found: {json.dumps(best_cfg)}   Ensemble: {chosen} networks averaged
Search converged: {converged_search}   Ensemble size converged: {converged_ensemble}

TEST 1 - unseen mice, 10 random splits:
{table(mouse)}

TEST 2 - held-out experiment:
{table(experiment)}

How validation error improved:
""" + "\n".join(f"  {name:22s} {score:.4f}" for name, score in trajectory) + "\n"

with open(f"{OUT}/FINAL.txt", "w", encoding="utf-8") as handle:
    handle.write(report)
with open(f"{OUT}/FINAL.json", "w", encoding="utf-8") as handle:
    json.dump({
        "cfg": best_cfg,
        "ens": chosen,
        "mouse": mouse["res"],
        "exp": experiment["res"],
        "trajectory": trajectory,
    }, handle, indent=2)

converged = converged_search and converged_ensemble
with open(f"{OUT}/FINISHED", "w", encoding="utf-8") as handle:
    handle.write("converged" if converged else "time cap reached, not converged")
log("search complete; portable copy performs no system or shutdown actions")
print(report)
LOG.close()
