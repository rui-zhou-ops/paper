"""Verified inputs for grouped development. No new scenes, annotations or submissions."""

from argparse import ArgumentParser
from pathlib import Path
from netcost_trial import BATCHES, require, pd, np, PAIR
from proximal_eval import joined, EVENT
import reliability_observed as n19
import multiframe_observed as n20
import effort_observed as n21
import proximal_observed as n22

TIME = [
    "score",
    "log_gap",
    "short",
    "new_size",
    "min_conf",
    "min_rel",
    "motion",
    "colour",
    "crowded",
    "log_n",
]
CONTEXT = [
    "min_conf",
    "min_rel",
    "new_size",
    "new_edge",
    "scene_size",
    "scene_conf",
    "scene_short",
    "scene_crowd",
]
RESERVED = {126, 307, 289, 239, 352}


def features(x):
    h = x.drop_duplicates(EVENT)
    scene = (
        h.assign(short=h.new_count.lt(3))
        .groupby("seq")
        .agg(
            scene_size=("new_size", "median"),
            scene_conf=("new_conf", "mean"),
            scene_short=("short", "mean"),
            scene_crowd=("new_crowd", "mean"),
        )
    )
    v = x.join(scene, on="seq", validate="many_to_one")
    return v.assign(
        log_gap=np.log1p(v.gap.clip(lower=0)),
        short=v.new_count.lt(3).astype(int),
        min_conf=np.minimum(v.new_conf, v.old_conf),
        min_rel=np.minimum(v.new_rel, v.old_rel),
        motion=v.motion_error.clip(upper=5),
        colour=v.colour_lab.clip(upper=100),
        crowded=np.maximum(v.old_crowd, v.new_crowd),
        log_n=np.log1p(v.groupby(EVENT).old.transform("size")),
        **({"strict_ok": v.audit.eq("correct")} if "audit" in v else {}),
    )


def cohorts(base):
    data = {}
    cameras = set()
    for i in BATCHES:
        t, x, _, _ = joined(base.parent / "node22", i)
        ids = {int(s[3:10]) for s in t["roster"].seq}
        require(
            len(ids) == len(t["roster"]) and not ids & (cameras | RESERVED),
            "Camera reused or reserved",
        )
        cameras.update(ids)
        x = features(x).assign(node=i)
        require(np.isfinite(x[TIME + CONTEXT].to_numpy(float)).all(), "Missing feature")
        require((x.direct == (x.strict_ok & ~x.skipped)).all(), "Unexpected label")
        data[i] = (t, x)
    return data


def history(base):
    frames = []
    for j, m in zip(BATCHES, [n19, n20, n21, n22], strict=True):
        path = base.parent / f"node{j}"
        v = m.verify(path, path / f"node{j}-review.html", path / f"node{j}-review.json")
        if j == 21:
            v = v[0]
        if j < 22:
            v = v[v.focus.eq(0)]
        cols = ["seq", "target", "other", "active"]
        a = v[cols].copy().rename(columns=dict(target="new", other="old"))
        frames.append(a.assign(round=j))
    q = pd.concat(frames, ignore_index=True)
    require(
        len(q) == 172
        and q.active.gt(0).all()
        and not q.duplicated(["seq", "new", "old"]).any(),
        "Unexpected review history",
    )
    return q


def timing(base, data):
    actual = history(base)
    raw = pd.concat([x for _, x in data.values()], ignore_index=True)
    v = actual.merge(
        raw[["node", *PAIR, *TIME]], on=["seq", "new", "old"], validate="one_to_one"
    )
    require(len(v) == len(actual), "Missing historic link")
    return v.assign(seconds=v.active / 1000)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--base", type=Path, required=True)
    a = p.parse_args()
    d = cohorts(a.base)
    print([(i, len(t["roster"]), len(x), x.eligible.sum()) for i, (t, x) in d.items()])
    v = timing(a.base, d)
    print(v.groupby(["node", "round"]).seconds.agg(["size", "sum"]))
