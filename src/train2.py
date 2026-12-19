"""Tuned/ensembled GRU for tumor growth forecasting.

--mode mouse: repeated random splits by mouse/model series.
--mode exp: leave-one-experiment-out evaluation.
The latter is generally more conservative when experiment groups are well defined.
"""
import argparse
import json
import time

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from scipy.optimize import curve_fit

p = argparse.ArgumentParser()
p.add_argument("--csv", default="combined_long.csv")
p.add_argument("--k", type=int, default=4)
p.add_argument("--H", type=int, default=2)
p.add_argument("--hidden", type=int, default=64)
p.add_argument("--layers", type=int, default=2)
p.add_argument("--dropout", type=float, default=.1)
p.add_argument("--lr", type=float, default=2e-3)
p.add_argument("--wd", type=float, default=1e-4)
p.add_argument("--ens", type=int, default=1)
p.add_argument("--abs", type=int, default=0)
p.add_argument("--mode", choices=("mouse", "exp"), default="mouse")
p.add_argument("--seeds", type=int, default=10)
p.add_argument("--base", type=int, default=0)
p.add_argument("--threads", type=int, default=3)
p.add_argument("--out", default="")
a = p.parse_args()
torch.set_num_threads(a.threads)
NIN = 3 + a.abs


def windows(d):
    X, Y, Tf = [], [], []
    for _, g in d.groupby("id"):
        g = g.sort_values("t")
        ly = np.log(np.maximum(g.v.values, 1e-3))
        f = g.chemo.values
        t = g.t.values.astype(float)
        for i in range(len(g) - a.k - a.H + 1):
            cols = [
                ly[i:i + a.k],
                f[i:i + a.k],
                (t[i:i + a.k] - t[i + a.k - 1]) / 10,
            ]
            if a.abs:
                cols.append(t[i:i + a.k] / 30)
            X.append(np.stack(cols, 1))
            Y.append(ly[i + a.k:i + a.k + a.H])
            Tf.append((t[i + a.k:i + a.k + a.H] - t[i + a.k - 1]) / 10)
    return [np.array(z, np.float32) for z in (X, Y, Tf)]


class Net(nn.Module):
    def __init__(self, mu, sd):
        super().__init__()
        self.mu, self.sd = mu, sd
        h = a.hidden
        self.g = nn.GRU(
            NIN,
            h,
            num_layers=a.layers,
            dropout=a.dropout if a.layers > 1 else 0,
            batch_first=True,
        )
        self.o = nn.Sequential(
            nn.Linear(h + a.H, h),
            nn.ReLU(),
            nn.Linear(h, a.H),
        )

    def forward(self, x, tf):
        z = x.clone()
        z[..., 0] = (z[..., 0] - self.mu) / self.sd
        output, _ = self.g(z)
        return x[:, -1:, 0] + self.o(torch.cat([output[:, -1], tf], 1))


def fit(tr, va, mu, sd, seed):
    torch.manual_seed(seed)
    net = Net(mu, sd)
    opt = torch.optim.Adam(net.parameters(), a.lr, weight_decay=a.wd)
    tensor = torch.tensor
    Xt, Yt, Tt = [tensor(z) for z in tr]
    Xv, Yv, Tv = [tensor(z) for z in va]
    best, best_state, bad = 1e9, None, 0

    for _epoch in range(300):
        net.train()
        perm = torch.randperm(len(Xt))
        for i in range(0, len(perm), 64):
            batch = perm[i:i + 64]
            opt.zero_grad()
            nn.functional.mse_loss(net(Xt[batch], Tt[batch]), Yt[batch]).backward()
            opt.step()

        net.eval()
        with torch.no_grad():
            validation_loss = nn.functional.mse_loss(net(Xv, Tv), Yv).item()
        if validation_loss < best:
            best = validation_loss
            bad = 0
            best_state = {k: v.clone() for k, v in net.state_dict().items()}
        else:
            bad += 1
        if bad >= 30:
            break

    if best_state is None:
        raise RuntimeError("Training did not produce a checkpoint")
    net.load_state_dict(best_state)
    net.eval()
    return net


def gomp(t, ln_k, rate, ln_v0):
    return ln_k - (ln_k - ln_v0) * np.exp(-rate * t)


def evaluate(df, train_ids, validation_ids, test_ids, seed):
    train, validation, test = [
        windows(df[df.id.isin(ids)])
        for ids in (train_ids, validation_ids, test_ids)
    ]
    if len(test[0]) == 0 or len(train[0]) == 0 or len(validation[0]) == 0:
        return None

    mu = float(train[0][..., 0].mean())
    sd = float(train[0][..., 0].std() + 1e-6)
    nets = [fit(train, validation, mu, sd, seed * 100 + j) for j in range(a.ens)]
    tensor = torch.tensor
    predict = lambda d: np.mean(
        [net(tensor(d[0]), tensor(d[2])).detach().numpy() for net in nets],
        axis=0,
    )
    rmse = lambda pred, d: np.sqrt(((pred - d[1]) ** 2).mean(0))
    out = {"GRU": rmse(predict(test), test), "_val": rmse(predict(validation), validation)}

    if a.base:
        X, _Y, Tf = test
        last = X[:, -1, 0:1]
        dt = Tf * 10
        tl = X[:, :, 2] * 10
        persistence = np.repeat(last, a.H, axis=1)
        gompertz = persistence.copy()
        slope = (X[:, -1, 0] - X[:, -3, 0]) / np.maximum(tl[:, -1] - tl[:, -3], 1e-3)

        for i in range(len(X)):
            y = X[i, :, 0]
            try:
                params = curve_fit(
                    gomp,
                    tl[i],
                    y,
                    p0=[y.max() + 1, .1, y[0]],
                    bounds=([y.max(), 1e-4, -5], [y.max() + 8, 2, 12]),
                    maxfev=2000,
                )[0]
                gompertz[i] = gomp(dt[i], *params)
            except Exception:
                pass

        out.update({
            "Gompertz": rmse(gompertz, test),
            "Persistence": rmse(persistence, test),
            "Exponential": rmse(last + slope[:, None] * dt, test),
        })

    out["_n"] = len(test[0])
    return out


df = pd.read_csv(a.csv)
required = {"id", "t", "v", "chemo"}
missing = required - set(df.columns)
if missing:
    raise ValueError(f"CSV is missing required columns: {sorted(missing)}")
df["exp"] = df.id.astype(str).str.split("|").str[0]

folds = []
if a.mode == "mouse":
    for seed in range(a.seeds):
        rng = np.random.default_rng(seed)
        ids = df.id.unique()
        rng.shuffle(ids)
        n = len(ids)
        folds.append((
            ids[:int(.7 * n)],
            ids[int(.7 * n):int(.85 * n)],
            ids[int(.85 * n):],
            seed,
        ))
else:
    for seed, experiment in enumerate(sorted(df.exp.unique())):
        rng = np.random.default_rng(seed)
        rest = df[df.exp != experiment].id.unique()
        rng.shuffle(rest)
        split = int(.85 * len(rest))
        folds.append((
            rest[:split],
            rest[split:],
            df[df.exp == experiment].id.unique(),
            seed,
        ))

results, started = [], time.time()
for train_ids, validation_ids, test_ids, seed in folds:
    result = evaluate(df, train_ids, validation_ids, test_ids, seed)
    if result:
        results.append(result)
        print(
            f"fold {seed}: n={result['_n']} GRU={result['GRU'].mean():.3f}"
            + "".join(
                f" {name}={result[name].mean():.3f}"
                for name in ("Gompertz", "Persistence")
                if name in result
            )
            + f" ({time.time() - started:.0f}s)",
            flush=True,
        )

if not results:
    raise RuntimeError("No evaluation fold produced forecast windows")

summary = {}
for key in [key for key in results[0] if not key.startswith("_")] + ["_val"]:
    array = np.array([result[key] for result in results])
    weights = np.array([result["_n"] for result in results], dtype=float)
    per_fold_mean = array.mean(1)
    summary[key] = {
        "mean": float(per_fold_mean.mean()),
        "std": float(per_fold_mean.std()),
        "wmean": float((per_fold_mean * weights).sum() / weights.sum()),
        "per_step": array.mean(0).tolist(),
    }

payload = {"cfg": vars(a), "res": summary}
print("SUMMARY", json.dumps(payload))
if a.out:
    with open(a.out, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
