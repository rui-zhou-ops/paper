"""Use a matched cohort and fixed schedule for selective acceptance experiments."""

import argparse
import os
import sys
from functools import lru_cache
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from experiment import COUNTS, FOLD, add_rates, select
from policy import Events, decide, evaluate, features, pack

GRID = (
    0.1,
    0.2,
    0.3,
    0.4,
    0.5,
    0.6,
    0.7,
    0.75,
    0.775,
    0.8,
    0.825,
    0.85,
    0.875,
    0.9,
    0.925,
    0.95,
    0.96,
    0.97,
    0.98,
    0.99,
    0.995,
)
TARGETS = (0.10, 0.075, 0.05)
METHODS = ("fixed2", "fixed5", "cascade")
KEYS = ["seq", "new", "old", "start", "delay"]


def probability(x, y, train, test):
    if len(np.unique(y[train])) == 1:
        return np.full(test.sum(), y[train].mean())
    model = HistGradientBoostingClassifier(
        max_iter=65,
        learning_rate=0.08,
        max_leaf_nodes=9,
        min_samples_leaf=35,
        l2_regularization=2.0,
        early_stopping=False,
        random_state=17,
    )
    return model.fit(x[train], y[train]).predict_proba(x[test])[:, 1]


def action(ev, method, q):
    if q > 1:
        return decide(ev, "now", q)
    if method == "cascade":
        # Evaluate only after +2. A weak score at +2 may recover at +5 or +10.
        p = ev.p.copy()
        p[:, 0] = 0
        return decide(Events(ev.keys, p, ev.old, ev.remaining), "first_pass", q)
    return decide(ev, method, q)


def datasets(case):
    raw = pd.read_csv(HERE.parent / "data" / f"{case}.csv.gz")
    ctx = pd.read_csv(HERE / "data" / f"{case}_context.csv.gz")
    assert raw[KEYS].equals(ctx[KEYS]), "Mismatched observation keys"
    x = features(raw)
    extra = ctx.drop(columns=KEYS).to_numpy(float)
    return raw, x, np.column_stack([x, extra])


def run(case, out, model_type):
    raw, base, full = datasets(case)
    x = base if model_type == "geometry" else full
    folds = raw.seq.str[:3].map(FOLD).to_numpy(int)
    y = (raw.audit == "correct").to_numpy()
    known = raw.audit.isin(["correct", "wrong"]).to_numpy()
    last = (
        pd.read_csv(HERE.parent / "data" / f"{case}_audit.csv").set_index("seq").frames
    )

    @lru_cache(None)
    def scores(held):
        test = np.isin(folds, held)
        pred = np.zeros(len(x))
        if model_type == "split":
            observable = probability(x, known, ~test, test)
            identity = probability(x, y, ~test & known, test)
            pred[test] = observable * identity
        else:
            pred[test] = probability(x, y, ~test, test)
        return pred

    detail = []
    report = []
    for held in range(5):
        # Each inner calibration sequence and the outer test fold are excluded
        # when producing that sequence's calibration predictions.
        p = np.zeros(len(raw))
        for other in range(5):
            if other == held:
                continue
            v = folds == other
            p[v] = scores(tuple(sorted([other, held])))[v]
        test = folds == held
        vc, labels = pack(raw[~test], p[~test], last)
        ev, truth = pack(raw[test], scores((held,))[test], last)
        for method in METHODS:
            val = [
                dict(q=q, **evaluate(vc, labels, action(vc, method, q))) for q in GRID
            ]
            for target in TARGETS:
                q = select(val, target)
                ref = next((v for v in val if v["q"] == q), None)
                d = action(ev, method, q)
                report.append(
                    dict(
                        case=case,
                        model=model_type,
                        method=method,
                        target=target,
                        fold=held,
                        q=q,
                        cal_auto=ref["auto"] if ref else 0,
                        cal_correct=ref["correct"] if ref else 0,
                        **evaluate(ev, truth, d),
                    )
                )
                detail.append(
                    evaluate(ev, truth, d, True).assign(
                        fold=held, q=q, model=model_type, method=method, target=target
                    )
                )
    summary = pd.DataFrame(report)
    add_rates(summary).to_csv(
        out / f"{case}_{model_type}_folds.csv", index=False, float_format="%.9g"
    )
    combined = (
        summary.groupby(["case", "model", "method", "target"], sort=False)[COUNTS]
        .sum()
        .reset_index()
    )
    metrics = add_rates(combined)
    metrics.to_csv(
        out / f"{case}_{model_type}_summary.csv", index=False, float_format="%.9g"
    )
    pd.concat(detail, ignore_index=True).to_csv(
        out / f"{case}_{model_type}_decisions.csv.gz",
        index=False,
        float_format="%.9g",
        compression={"method": "gzip", "mtime": 0},
    )
    print(case, model_type, flush=True)
    print(
        metrics[
            [
                "method",
                "target",
                "auto",
                "correct",
                "wrong",
                "returns",
                "unknown",
                "upper",
                "mean_wait",
            ]
        ].to_string(index=False),
        flush=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=HERE / "results")
    p.add_argument(
        "--models",
        nargs="+",
        default=["split", "combined", "geometry"],
        choices=["split", "combined", "geometry"],
    )
    p.add_argument(
        "--cases",
        nargs="+",
        default=["SORT30", "ByteTrack30"],
        choices=["SORT30", "ByteTrack30"],
    )
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for case in args.cases:
        for model in args.models:
            run(case, args.out, model)
