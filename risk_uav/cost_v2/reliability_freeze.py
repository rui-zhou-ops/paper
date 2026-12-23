"""Calibrate on node 18, freeze scores, paths and localization without reading new labels."""

from argparse import ArgumentParser
from pathlib import Path
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from unify_freeze import (
    frozen as node18,
    tables,
    PUBLIC as BEFORE,
    seal,
    read_locked,
    EVENT,
    PAIR,
)
from unify_eval import assess
from unify_overlap import joint_choices
from paths_opt import prepare
from reliability_front import VIDEOS
from reliability_box import compute, endpoints, frame_choices, require, np, pd
from separation import digest

PUBLIC = BEFORE.parent / "reliability"
MODES = ("platt", "separate", "calibrated")


def frozen(base):
    return read_locked(base / "locked", PUBLIC)


def features(t, d):
    x = t["attributes"]
    g = t["graph"]
    require(x[PAIR].equals(g[PAIR]), "Frame relation order")
    q = endpoints(x, d)
    raw = x.unify_p
    out = pd.DataFrame(
        dict(
            score=logit(raw.clip(1e-6, 1 - 1e-6)),
            obs=logit(g.known_p.clip(1e-6, 1 - 1e-6)),
            id0=logit(g.same_cond.clip(1e-6, 1 - 1e-6)),
            conflict=x.conflict.astype(float),
            weak=(x.old_weak | x.new_weak).astype(float),
            aux=x.aux,
            head=q.head_n,
            live=g.live,
        )
    )
    return pd.concat([out, q.drop(columns="head_n")], axis=1)


def recalibrate(old, new, audit):
    known = audit.isin(["correct", "wrong"])
    same = audit.eq("correct")
    out = pd.DataFrame(index=new.index)

    def probabilities(cols, labels, eligible):
        use = eligible & old.live
        model = make_pipeline(
            StandardScaler(), LogisticRegression(C=1.0, max_iter=1500)
        )
        model.fit(old.loc[use, cols], labels[use])
        return np.where(new.live, model.predict_proba(new[cols])[:, 1], 0.0)

    out["platt_p"] = probabilities(["score"], same, old.live)
    for m in ("separate", "calibrated"):
        extra = (
            ["old_rel", "new_rel", "old_iou", "new_iou"] if m == "calibrated" else []
        )
        q = probabilities(
            ["obs", "weak", "head", "conflict", "aux"] + extra, known, old.live
        )
        p = probabilities(["score", "id0", "conflict", "aux"], same, known)
        out[m + "_known"] = q
        out[m + "_identity"] = p
        out[m + "_p"] = q * p
    return out


def calibrate(base, t):
    dev = base.parent / "node18"
    old = node18(dev)
    ref = assess(dev, old, dev / "val.zip")[0]
    a, b = compute(dev, base, old["roster"], t["roster"])
    y = old["graph"][PAIR].merge(ref, on=PAIR, validate="one_to_one")
    require(y[PAIR].equals(old["graph"][PAIR]), "Unlabeled development")
    u = features(old, a)
    v = features(t, b)
    scores = recalibrate(u, v, y.audit)
    x = pd.concat([t["attributes"], scores], axis=1)
    for m in MODES:
        p = scores[m + "_p"]
        bad = (scores[m + "_known"] - p) if m != "platt" else 1 - p
        g = prepare(x[PAIR].assign(p=p, bad=bad), t["spans"])
        x[m + "_g"] = g.g
        take = joint_choices(g, t["overlap"]).assign(method=m)
        t["automatic"] = pd.concat([t["automatic"], take], ignore_index=True)
    t["attributes"] = x
    t["boxes"] = b
    t["actions"] = frame_choices(base, t, b)
    take = t["automatic"].query("method=='calibrated'")
    t["review18"] = t.pop("review")
    t["review"] = x[~x.set_index(EVENT).index.isin(take.set_index(EVENT).index)][
        PAIR + ["calibrated_p", "calibrated_g", "calibrated_known"]
    ].copy()
    t["roster"]["original_sha256"] = [
        (base / "front" / s / "original.sha256").read_text() for s in t["roster"].seq
    ]
    print("auto", t["automatic"].method.value_counts().to_dict(), flush=True)
    print("actions", t["actions"].action.value_counts().to_dict(), flush=True)
    return t


def run(base, videos=VIDEOS):
    with threadpool_limits(limits=1):
        return calibrate(base, tables(base, videos))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    a = p.parse_args()
    seal(run(a.base), a.base / "locked")
