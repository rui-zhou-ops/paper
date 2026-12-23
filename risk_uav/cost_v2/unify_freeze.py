"""Apply frozen historical methods and node 18 to the same VisDrone graph."""

from argparse import ArgumentParser
from pathlib import Path
from unittest.mock import patch
from attributes_freeze import legacy_tables, choices, estimate, seal, read_locked, RES
from joint_model import continuity, posterior, odds
from paths_opt import prepare, choose
from strata import FOLD, EVENT, digest
from unify_front import VIDEOS
from unify_overlap import joint_choices, schedule, proposals, np, pd, PAIR, require

PUBLIC = RES / "unify"


def frozen(base):
    return read_locked(base / "locked", PUBLIC)


def tables(base, videos=VIDEOS):
    front = base / "front"
    hist = base.parent
    active = {
        s: n for s, n in videos.items() if (front / s / "sort.txt").stat().st_size
    }
    with patch.dict(FOLD, {"uav": 0}):
        t = legacy_tables(front, hist / "node15/dev.npz", active, keep_scores=True)
        x, graphs, spans, _ = estimate(
            hist,
            hist / "node16/views",
            hist / "node16/development.npz",
            videos=active,
            target=base,
        )
    require(
        spans.equals(t["spans"]) and x[PAIR].equals(t["graph"][PAIR]), "Changed edges"
    )
    for s, n in videos.items():
        if s in active:
            continue
        path = front / s
        empty = dict(
            seq=s,
            frames=n,
            width=int((path / "width.txt").read_text()),
            fold=0,
            events=0,
            frames_sha256=(path / "frames.sha256").read_text(),
            **{
                f + "_sha256": digest(path / (f + ".txt"))
                for f in ("sort", "byte", "detections")
            }
        )
        t["roster"] = pd.concat([t["roster"], pd.DataFrame([empty])], ignore_index=True)
    t["roster"] = t["roster"].sort_values("seq")
    for index, name in enumerate(("raw_width", "raw_height")):
        t["roster"][name] = [
            int((front / s / "size.txt").read_text().split()[index])
            for s in t["roster"].seq
        ]
    t["automatic"] = pd.concat(
        [t["automatic"], choices(graphs, x, t["automatic"])], ignore_index=True
    )
    # Node 17 no_road. No previous road coordinates are used in this scene.
    x["aux"] = continuity(base, x, active)
    for c in ["reverse", "solid", "median", "lateral"]:
        x[c] = False
    x["parking"] = 0
    f = graphs["fusion"]
    q = (f.p + f.bad).where(f.live, 0)
    p = posterior((f.p / q.where(q > 0)).fillna(0), odds(x, "no_road"))
    g = prepare(x[PAIR].assign(p=q * p, bad=q * (1 - p)), spans)
    for name in ["no_road", "unify"]:
        x[name + "_p"] = g.p
        x[name + "_g"] = g.g
    prev = pd.concat([choose(v, "path")[PAIR] for _, v in g.groupby("seq")]).assign(
        method="no_road"
    )
    overlap, t["coverage"] = proposals(front, videos)
    t["overlap"] = schedule(overlap)
    selected = joint_choices(g, overlap)
    t["automatic"] = pd.concat([t["automatic"], prev, selected], ignore_index=True)
    t["attributes"] = x
    t["review"] = x[~x.set_index(EVENT).index.isin(selected.set_index(EVENT).index)][
        PAIR + ["unify_p", "unify_g"]
    ].copy()
    print(t["coverage"].to_string(index=False), flush=True)
    print(t["automatic"].method.value_counts().to_dict(), flush=True)
    print("manual relations", len(t["review"]), flush=True)
    return t


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    a = p.parse_args()
    seal(tables(a.base), a.base / "locked")
