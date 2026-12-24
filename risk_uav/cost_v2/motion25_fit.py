"""Node 25J. Cross-fit two-stage evidence and direct comparators, by camera batch."""

from argparse import ArgumentParser
from hashlib import sha256
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from motion25_evidence import BATCH
from netcost_data import CONTEXT, PAIR, cohorts, require
from proximal_model import VARIANTS

SWITCHES = ("base", "C", "R", "T", "CR", "CT", "RT", "CRT")
PRIMARY = "stack_CRT"
BASE = "stack_base"
OLD = VARIANTS["joint"]


def features(cols, arm):
    require(arm in SWITCHES, "Unexpected arm")
    prefixes = [s + "_" for s in arm if s in "CRT"]
    if "C" in arm and "T" in arm:
        prefixes.append("CT_")
    return OLD + sorted(k for k in cols if k.startswith(tuple(prefixes)))


def development(root, evidence):
    path = evidence / "features.csv"
    require(
        sha256(path.read_bytes()).hexdigest()
        == (evidence / "features.sha256").read_text(),
        "Feature digest",
    )
    feat = pd.read_csv(path, float_precision="round_trip")
    require(
        len(feat) == 5510
        and set(feat) == set(PAIR + features(feat.columns, "CRT")[len(OLD) :]),
        "Unexpected fields",
    )
    data = cohorts(root / "node23")
    rows = []
    for t, x in data.values():
        rows.append(
            x.loc[
                x.eligible,
                list(
                    dict.fromkeys(
                        [
                            *PAIR,
                            "node",
                            *OLD,
                            *CONTEXT,
                            "audit",
                            "strict_ok",
                            "direct",
                            "skipped",
                        ]
                    )
                ),
            ]
        )
    v = pd.concat(rows, ignore_index=True).merge(feat, on=PAIR, validate="one_to_one")
    require(
        len(v) == 5510 and v.direct.sum() == 561 and v.strict_ok.sum() == 696,
        "Reference totals",
    )
    require(
        set(v.audit) == {"unknown", "wrong", "correct"}
        and (v.direct <= v.strict_ok).all(),
        "Audit categories",
    )
    require(
        set(v.node) == set(BATCH) and v.groupby("seq").node.nunique().max() == 1,
        "Leakage",
    )
    return data, v


def model(x, y):
    return HistGradientBoostingClassifier(
        max_iter=100,
        learning_rate=0.075,
        max_leaf_nodes=9,
        l2_regularization=2,
        min_samples_leaf=15,
        random_state=2201,
        early_stopping=False,
    ).fit(x, y)


def fit_heads(train, inputs, cols, include_direct):
    require(
        not set(train.seq) & set(inputs.seq) and set(inputs) == {"seq", *cols},
        "Outer leak",
    )
    known = train.audit.ne("unknown")
    y = train.direct
    heads = {
        "known": model(train[cols], known),
        "conditional": model(train.loc[known, cols], y[known]),
    }
    if include_direct:
        heads["direct_tree"] = model(train[cols], y)
    a = pd.DataFrame(
        {k: m.predict_proba(inputs[cols])[:, 1] for k, m in heads.items()},
        index=inputs.index,
    )
    a["product"] = a.known * a.conditional
    return a


def calibration(train, targets, test, kind):
    cols = ["known", "conditional", "product"] if kind == "stack" else ["direct_tree"]

    def x(v):
        u = logit(v[cols].clip(1e-5, 1 - 1e-5))
        return pd.concat([u, v[CONTEXT]], axis=1)

    require(
        not set(train.seq) & set(test.seq)
        and train.index.equals(targets.index)
        and not set(test) & {"strict_ok", "direct", "audit", "skipped"},
        "Calibration leak",
    )
    a, b = x(train), x(test)
    preds = []
    for label in ("strict_ok", "direct"):
        clf = make_pipeline(StandardScaler(), LogisticRegression(C=0.2, max_iter=2000))
        clf.fit(a, targets[label])
        preds.append(clf.predict_proba(b)[:, 1])
    return np.minimum(*preds)


def nested(v, arm):
    cols = features(v.columns, arm)
    # Cache every distinct pair and triple of training batches once per arm.
    predictions = {}
    for size in (2, 3):
        for ids in combinations(BATCH, size):
            ok = v.node.isin(ids)
            out = fit_heads(v[ok], v.loc[~ok, ["seq"] + cols], cols, arm != "base")
            predictions[ids] = out.join(v[["seq", *CONTEXT]], validate="one_to_one")
    result = []
    for i in BATCH:
        outer = tuple(k for k in BATCH if k != i)
        test = predictions[outer]
        inner = []
        for j in outer:
            a = predictions[tuple(k for k in outer if k != j)]
            inner.append(a.loc[v.index[v.node == j]])
        train = pd.concat(inner)
        require(
            set(test.index) == set(v.index[v.node == i])
            and set(train.index) == set(v.index[v.node != i])
            and train.index.is_unique,
            "Incomplete split",
        )
        q = pd.DataFrame({"product_" + arm: test["product"]}, index=test.index)
        for kind in ["stack", "scene"] if arm != "base" else ["stack"]:
            q[kind + "_" + arm] = calibration(
                train, v.loc[train.index, ["strict_ok", "direct"]], test, kind
            )
        result.append(q)
    return pd.concat(result).sort_index()


def fit(root, evidence, out):
    out.mkdir(parents=True, exist_ok=False)
    _, v = development(root, evidence)
    scores = v[PAIR].copy()
    with threadpool_limits(limits=1):
        for arm in SWITCHES:
            pred = nested(v, arm)
            require(
                pred.index.equals(v.index)
                and np.isfinite(pred.to_numpy()).all()
                and pred.min().min() >= 0
                and pred.max().max() <= 1,
                "Incomplete score",
            )
            scores = scores.join(pred)
            print(arm, len(features(v.columns, arm)), len(pred), flush=True)
    require(len(scores.columns) == len(PAIR) + 23, "Arm count")
    path = out / "scores.csv"
    scores.to_csv(path, index=False)
    (out / "scores.sha256").write_text(sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("root", "evidence", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    fit(args.root, args.evidence, args.out)
