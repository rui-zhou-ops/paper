"""25K. Nested batch isolation, endpoint supervision, scene and local calibration."""

from argparse import ArgumentParser
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from motion25_fit import CONTEXT, features
from scene25_evidence import BATCH, END, MID, PAIR, SCENE, cached, require

PRIMARY = "ESAM"
ARMS = tuple(
    "".join(k for k, yes in zip(PRIMARY, bits, strict=True) if yes) or "base"
    for bits in product((0, 1), repeat=4)
) + ("equal_ESM",)
EXTRA = ["q_old", "q_new", "q_min"]


def tree():
    return HistGradientBoostingClassifier(
        max_iter=100,
        learning_rate=0.075,
        max_leaf_nodes=9,
        l2_regularization=2,
        min_samples_leaf=15,
        random_state=2201,
        early_stopping=False,
    )


def event_weights(v):
    w = 1 / v.groupby(["seq", "new"]).old.transform("size")
    return w / w.mean()


def split(v, e, ids):
    train = v.node.isin(ids)
    fit = e.node.isin(ids)
    require(
        not set(v.loc[train, "seq"]) & set(v.loc[~train, "seq"])
        and not set(e.loc[fit, "seq"]) & set(e.loc[~fit, "seq"]),
        "Repeated camera",
    )
    a = e[fit]
    b = e[~fit]
    ep = tree().fit(a[END], a.reason.eq("ok")).predict_proba(b[END])[:, 1]
    idx = b[["seq", "track", "head"]].assign(q=ep).set_index(["seq", "track", "head"]).q
    u = v[train]
    x = v[~train]
    out = x[["seq", *CONTEXT, *SCENE]].copy()
    for side, head in [("old", 0), ("new", 1)]:
        keys = pd.MultiIndex.from_arrays([x.seq, x[side], np.full(len(x), head)])
        out["q_" + side] = idx.loc[keys].to_numpy()
    out["q_min"] = np.minimum(out.q_old, out.q_new)
    w = event_weights(u)
    for mid in (False, True):
        cols = features(v.columns, "RT") + (MID if mid else [])
        clf = tree().fit(u[cols], u.direct, sample_weight=w)
        out["joint_m" if mid else "joint"] = clf.predict_proba(x[cols])[:, 1]
    return out


def contexts(v, arm):
    z = pd.DataFrame(
        {"score": logit(v["joint_m" if "M" in arm else "joint"].clip(1e-5, 1 - 1e-5))}
    )
    z[CONTEXT] = v[CONTEXT]
    if "E" in arm:
        z[EXTRA] = logit(v[EXTRA].clip(1e-5, 1 - 1e-5))
    if "S" in arm:
        z[SCENE] = v[SCENE]
    return z


def weights(train, test, mode):
    if mode == "plain":
        return np.ones(len(train))
    mass = 1 / train.groupby("seq").seq.transform("size").to_numpy()
    if mode == "local":
        require(test.seq.nunique() == 1, "One target camera required")
        ref = train.drop_duplicates("seq").set_index("seq")[SCENE]
        sd = ref.std(ddof=0).replace(0, 1)
        dist = ((ref - test.iloc[0][SCENE].astype(float)) / sd).pow(2).mean(axis=1)
        kernel = 0.1 + 0.9 * np.exp(-0.5 * dist)
        mass *= train.seq.map(kernel).to_numpy()
    else:
        require(mode == "equal", "Mode")
    return mass / mass.mean()


def calibrate(train, labels, test, arm):
    require(
        set(train) == set(test) == {"seq", *CONTEXT, *SCENE, *EXTRA, "joint", "joint_m"}
        and train.index.equals(labels.index)
        and not set(train.seq) & set(test.seq),
        "Calibration leak",
    )
    a, b = contexts(train, arm), contexts(test, arm)
    ans = []
    mode = "local" if "A" in arm else ("equal" if arm == "equal_ESM" else "plain")
    groups = test.groupby("seq") if mode == "local" else [("all", test)]
    for _, x in groups:
        w = weights(train, x, mode)
        norm = StandardScaler().fit(a, sample_weight=w)
        src, dst = norm.transform(a), norm.transform(b.loc[x.index])
        est = []
        for key in ("strict_ok", "direct"):
            clf = LogisticRegression(C=0.2, max_iter=2000).fit(
                src, labels[key], sample_weight=w
            )
            est.append(clf.predict_proba(dst)[:, 1])
        ans.append(pd.Series(np.minimum(*est), index=x.index))
    return pd.concat(ans).sort_index()


def nested(v, e):
    predictions = {}
    for size in (2, 3):
        for ids in combinations(BATCH, size):
            predictions[ids] = split(v, e, ids)
    rows = []
    for i in BATCH:
        ids = tuple(k for k in BATCH if k != i)
        test = predictions[ids]
        train = pd.concat(
            [
                predictions[tuple(k for k in ids if k != j)].loc[v.index[v.node.eq(j)]]
                for j in ids
            ]
        )
        require(
            train.index.is_unique
            and set(train.index) == set(v.index[v.node != i])
            and set(test.index) == set(v.index[v.node == i]),
            "Non-disjoint folds",
        )
        y = v.loc[train.index, ["strict_ok", "direct"]]
        block = test[EXTRA].copy()
        for arm in ARMS:
            block[arm] = calibrate(train, y, test, arm)
        rows.append(block)
        print("Outer", i, len(test), len(train), flush=True)
    return pd.concat(rows).sort_index()


def run(src, out):
    v, e = (cached(src, k) for k in ("edges", "endpoints"))
    require(
        len(v) == 5510
        and len(e) == 4864
        and e.seq.nunique() == 23
        and set(v.seq) == set(e.seq),
        "Population",
    )
    with threadpool_limits(1):
        scores = nested(v, e)
    require(
        scores.index.equals(v.index)
        and scores.notna().all().all()
        and scores.min().min() >= 0
        and scores.max().max() <= 1,
        "Probabilities",
    )
    out.mkdir(parents=True, exist_ok=False)
    path = out / "scores.csv"
    v[PAIR].join(scores).to_csv(path, index=False, lineterminator="\n")
    path.with_suffix(".sha256").write_text(sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = ArgumentParser()
    for name in ("src", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    run(a.src, a.out)
