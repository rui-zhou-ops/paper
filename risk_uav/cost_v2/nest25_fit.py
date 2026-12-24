"""25M. Cross-fit five binary tasks on identical observable columns per arm."""

from argparse import ArgumentParser
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from capacity import check
from nest25_core import ARMS, EVENTS, STEPS, nested, project
from select25_fit import BATCH, KEYS, Y, base_features, data, join_inner, logits, parts
from select25_freeze import save

HEADS = ("q", "y", "p", "r", "d")
SCENES = {"": "plain", "S": "scene"}


def tasks(v):
    known = v.audit.ne("unknown")
    same = v.strict_ok
    check(
        (~v.direct | same).all()
        and (~same | known).all()
        and (same & ~v.direct).equals(v.skipped),
        "Nested labels",
    )
    return {"q": known, "y": same, "p": v.direct, "r": same[known], "d": v.direct[same]}


def columns(v, scene):
    cols = base_features(v)[SCENES[scene]]
    check(
        len(cols) == len(set(cols)) == 104 + 12 * bool(scene)
        and not set(cols) & set(KEYS + Y + ["o_ok", "n_ok"]),
        "Shared features",
    )
    return cols


def raw(v, ids, scenes):
    train = v[v.node.isin(ids)]
    test = v[~v.node.isin(ids)]
    check(not set(train.seq) & set(test.seq), "Training overlap")
    out = {}
    for scene in scenes:
        cols = columns(v, scene)
        for head, y in tasks(train).items():
            check(y.nunique() == 2, "Degenerate subgroup")
            clf = HistGradientBoostingClassifier(
                max_iter=90,
                max_leaf_nodes=8,
                learning_rate=0.07,
                min_samples_leaf=15,
                l2_regularization=3,
                early_stopping=False,
                random_state=2513,
            )
            clf.fit(train.loc[y.index, cols], y)
            out[scene + head] = clf.predict_proba(test[cols])[:, 1]
    return pd.DataFrame(out, index=test.index)


def calibrate(v, ids, blocks, records):
    inner = join_inner(v, ids, blocks)
    test = blocks[ids]
    check(
        not set(v.loc[inner.index, "seq"]) & set(v.loc[test.index, "seq"]),
        "Calibration overlap",
    )
    out = {}
    for head, y in tasks(v.loc[inner.index]).items():
        for scene in SCENES if len(ids) == 3 else ("S",):
            if len(ids) == 2 and head not in STEPS:
                continue
            key = scene + head
            lr = LogisticRegression(C=0.25, max_iter=1500)
            lr.fit(logits(inner.loc[y.index, [key]]), y)
            out[key] = lr.predict_proba(logits(test[[key]]))[:, 1]
            records.append(
                {
                    "training": "-".join(map(str, ids)),
                    "scene": int(bool(scene)),
                    "head": head,
                    "n": len(y),
                    "positive": int(y.sum()),
                    "slope": lr.coef_[0, 0],
                    "intercept": lr.intercept_[0],
                }
            )
    return pd.DataFrame(out, index=test.index)


def combine(frame, scene, kind):
    heads = {"A": "qyp", "P": "qyp", "C": "qrd"}[kind]
    a = frame[[scene + h for h in heads]].to_numpy()
    if kind == "A":
        return a
    if kind == "P":
        return np.asarray([project(row) for row in a])
    return np.asarray([nested(*row) for row in a])


def fit(v):
    blocks = {
        ids: raw(v, ids, SCENES if size >= 2 else ("S",))
        for size in (1, 2, 3)
        for ids in combinations(BATCH, size)
    }
    records = []
    trans = {
        ids: calibrate(v, ids, blocks, records)
        for size in (2, 3)
        for ids in combinations(BATCH, size)
    }
    scores = []
    transfers = []
    for held, ids in zip(BATCH, parts(BATCH), strict=True):
        ix = blocks[ids].index
        check(set(v.loc[ix, "node"]) == {held} and held not in ids, "Outer split")
        s = v.loc[ix, KEYS].copy()
        for arm in ARMS:
            scene = "S" if "S" in arm else ""
            pred = (trans if "T" in arm else blocks)[ids]
            s[[arm + "_" + e for e in EVENTS]] = combine(pred, scene, arm[0])
            if arm.startswith("C"):
                s[[arm + "_" + h for h in STEPS]] = pred[[scene + h for h in STEPS]]
        scores.append(s)
        train = join_inner(v, ids, trans)
        check(not set(ix) & set(train.index), "Transport split")
        transfers.append(
            v.loc[train.index, KEYS].assign(held=held, p=combine(train, "S", "C")[:, 2])
        )
    out = pd.concat(scores).sort_index()
    check(
        out.index.equals(v.index) and np.isfinite(out.drop(columns=KEYS)).all().all(),
        "Coverage",
    )
    return {
        "scores": out,
        "inner": pd.concat(transfers, ignore_index=True),
        "calibration": pd.DataFrame(records),
    }


if __name__ == "__main__":
    p = ArgumentParser()
    for k in ("k", "run"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    with threadpool_limits(1):
        save(a.run / "fit", fit(data(a.k)))
