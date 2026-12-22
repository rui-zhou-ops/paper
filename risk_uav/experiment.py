"""Grouped, out-of-fold exploratory benchmark on UAVDT tracker coordinates."""

import os

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from policy import METHODS, continuation, decide, evaluate, features, pack

ROOT = Path(__file__).resolve().parent
# Never split sequences sharing the first two digits. Fold k+1 is calibration.
GROUPS = [("02", "11"), ("04", "14"), ("06", "08"), ("07", "10"), ("13",)]
FOLD = {f"M{prefix}": k for k, group in enumerate(GROUPS) for prefix in group}
GRID = (
    0.02,
    0.05,
    0.1,
    0.2,
    0.3,
    0.4,
    0.5,
    0.6,
    0.65,
    0.7,
    0.75,
    0.8,
    0.825,
    0.85,
    0.875,
    0.9,
    0.925,
    0.95,
    0.975,
    0.99,
)
# Upper bound counts every unresolved acceptance as a failure of automatic verification.
TARGETS = {"upper05": 0.05, "upper10": 0.10, "upper20": 0.20}
COST = 0.003
MIN_CAL = 30
COUNTS = [
    "events",
    "auto",
    "review",
    "correct",
    "wrong",
    "returns",
    "unknown",
    "wait_sum",
    "waited",
    "conflicts",
]


def select(val, target):
    feasible = [
        x
        for x in val
        if x["auto"] >= MIN_CAL
        and x["auto"] - x["correct"] <= x["auto"] * target + 1e-10
    ]
    if not feasible:
        return 1.01  # abstain completely
    return max(feasible, key=lambda x: (x["auto"], -x["wait_sum"], x["q"]))["q"]


def add_rates(table):
    r = table.copy()
    den = r.auto.replace(0, np.nan)
    r["coverage"] = r.auto / r.events
    r["upper"] = 1 - r.correct / den
    r["lower"] = (r.wrong + r.returns) / den
    r["mean_wait"] = r.wait_sum / r.events
    r["review100"] = 100 * r.review / r.events
    return r


def run(source, out):
    name = source.name.split(".")[0]
    print(name, flush=True)
    df = pd.read_csv(source)
    last = pd.read_csv(source.with_name(name + "_audit.csv")).set_index("seq").frames
    folds = df.seq.str[:3].map(FOLD).to_numpy(int)
    assert set(folds) == set(range(5))
    x = features(df)
    y = (df.audit == "correct").to_numpy()
    summary, curve, details, raw = [], [], [], []

    @lru_cache(None)
    def predict(train):
        mask = np.isin(folds, train)
        model = HistGradientBoostingClassifier(
            max_iter=65,
            learning_rate=0.08,
            max_leaf_nodes=9,
            min_samples_leaf=35,
            l2_regularization=2.0,
            early_stopping=False,
            random_state=17,
        )
        model.fit(x[mask], y[mask])
        return model

    def score(train, fold):
        test = folds == fold
        assert fold not in train
        p = predict(tuple(sorted(train))).predict_proba(x[test])[:, 1]
        return pack(df[test], p, last)

    for test in range(5):
        cal = (test + 1) % 5
        train = set(range(5)) - {test, cal}
        # Cross-fit transition estimation inside the three training groups only.
        paths = np.concatenate([score(train - {k}, k)[0].p for k in sorted(train)])
        ev, truth = score(train, test)
        vc, labels = score(train, cal)
        np.savez_compressed(
            out / f"{name}_fold{test}.npz",
            p=ev.p,
            old=ev.old,
            keys=ev.keys.to_numpy(str),
            audit=truth,
            remaining=ev.remaining,
            paths=paths,
        )
        weights = {q: continuation(paths, q, COST) for q in GRID}
        for method in METHODS:
            calibration = []
            for q in GRID:
                a = evaluate(vc, labels, decide(vc, method, q, weights[q]))
                calibration.append(dict(q=q, **a))
                b = evaluate(ev, truth, decide(ev, method, q, weights[q]))
                curve.append(dict(fold=test, method=method, q=q, **b))
            for target, limit in TARGETS.items():
                q = select(calibration, limit)
                if q > 1:
                    d = decide(ev, "now", q)
                else:
                    d = decide(ev, method, q, weights[q])
                a = next((c for c in calibration if c["q"] == q), None)
                summary.append(
                    dict(
                        fold=test,
                        cal_fold=cal,
                        method=method,
                        target=target,
                        q=q,
                        cal_auto=a["auto"] if a else 0,
                        cal_correct=a["correct"] if a else 0,
                        **evaluate(ev, truth, d),
                    )
                )
                if target == "upper10":
                    details.append(
                        evaluate(ev, truth, d, True).assign(
                            fold=test, method=method, q=q
                        )
                    )
        # Paired view of waiting before calibration, no threshold or merging.
        for j, delay in enumerate([0, 2, 5, 10]):
            raw.append(
                ev.keys.assign(
                    fold=test,
                    delay=delay,
                    old=ev.old[:, j],
                    score=ev.p[:, j],
                    audit=truth[:, j],
                )
            )
        print("test", test, "calibration", cal, "events", len(ev.p), flush=True)
    for label, records, groups in [
        ("result", summary, ["target", "method"]),
        ("curve", curve, ["q", "method"]),
    ]:
        per_fold = pd.DataFrame(records)
        add_rates(per_fold).to_csv(
            out / f"{name}_{label}_folds.csv", index=False, float_format="%.8g"
        )
        all_counts = per_fold.groupby(groups, sort=False)[COUNTS].sum().reset_index()
        add_rates(all_counts).to_csv(
            out / f"{name}_{label}.csv", index=False, float_format="%.8g"
        )
    pd.concat(details).to_csv(
        out / f"{name}_decisions.csv.gz",
        index=False,
        float_format="%.8g",
        compression={"method": "gzip", "mtime": 0},
    )
    pd.concat(raw).to_csv(
        out / f"{name}_proposals.csv.gz",
        index=False,
        float_format="%.8g",
        compression={"method": "gzip", "mtime": 0},
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    ap.add_argument(
        "--cases", nargs="+", default=["SORT30", "ByteTrack30", "SORT90", "ByteTrack90"]
    )
    opts = ap.parse_args()
    opts.out.mkdir(exist_ok=True, parents=True)
    for case in opts.cases:
        run(opts.data / f"{case}.csv.gz", opts.out)
