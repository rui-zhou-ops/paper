"""Blinded, exploratory comparison of one joint vs two separate decisions."""

import json
from argparse import ArgumentParser
from itertools import combinations
from pathlib import Path

from strata import HERE, pd, np, require, digest
from paths_front import VIDEOS
from paths_freeze import locked
from paths_eval import audit_jobs, held_reference
from strata_timing import panels


def design(t, labels):
    p = t["plan"]
    sample = p[(p.scenario == "primary") & (p.method == "joint") & (p.b != -1)]
    data = audit_jobs(sample, labels, {})
    require(len(data) == 53, "Unexpected source")
    rng = np.random.default_rng(1501)
    trial = []
    pair = 0
    for subset, n in (
        (data[data.both == 1], 3),
        (data[data.wrong == 2], 4),
        (data[data.uncertain == 1], 5),
    ):
        pool = list(subset.itertuples())
        for _ in range(n):
            pair += 1
            i, j = min(
                combinations(range(len(pool)), 2),
                key=lambda z: (
                    pool[z[0]].seq != pool[z[1]].seq,
                    abs(pool[z[0]].issue - pool[z[1]].issue)
                    + abs(pool[z[0]].dual - pool[z[1]].dual),
                    z,
                ),
            )
            groups = [pool.pop(j), pool.pop(i)]
            for r, arm in zip(groups, rng.permutation(["joint", "split"])):
                first, second = map(int, rng.permutation([r.a, r.b]))
                jobs = (
                    [(first, second)] if arm == "joint" else [(first, -1), (second, -1)]
                )
                for new, other in jobs:
                    trial.append(
                        dict(
                            seq=r.seq,
                            old=r.old,
                            new=new,
                            winner=other,
                            role="C" if other != -1 else "S",
                            arm=arm,
                            swap=0,
                            pair=pair,
                        )
                    )
    # Separate the two single tasks from the same source by at least five pages.
    d = pd.DataFrame(trial)
    for _ in range(10000):
        x = d.iloc[rng.permutation(len(d))].reset_index(drop=True)
        order = (
            x[x.arm == "split"]
            .groupby("pair")
            .apply(lambda v: v.index.max() - v.index.min(), include_groups=False)
        )
        if order.min() >= 6:
            break
    else:
        raise ValueError("No separated order")
    x.insert(0, "item", np.arange(1, len(x) + 1))
    require(len(x) == 36 and x.groupby("pair").size().eq(3).all(), "Incomplete trial")
    return x


def build(t, labels, frames, tracks, out):
    trial = design(t, labels)
    out.mkdir(parents=True, exist_ok=False)
    f = out / "design.csv"
    trial.to_csv(f, index=False, lineterminator="\n", mode="x")
    tasks, images = panels(dict(pilot=trial, roster=t["roster"]), frames, tracks)
    tag = "paths15-v1-" + digest(f)
    payload = json.dumps(
        dict(tag=tag, items=tasks, images=images), separators=(",", ":")
    )
    page = (HERE / "paths_review.html").read_text(encoding="utf-8")
    with (out / "node15-time.html").open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(page.replace("/*PAYLOAD*/null", payload))
    print(tag, len(tasks), len(images))


def validate(obj, trial, tag):
    require(obj.get("tag") == tag and isinstance(obj.get("rows"), list), "Wrong trial")
    records = obj["rows"]
    require(len(records) == len(trial) == 36, "Incomplete timing")
    for r, v in zip(records, trial.itertuples()):
        require(
            set(r) == {"item", "answers", "active", "wall", "first", "edits", "pauses"}
            and type(r["item"]) is int
            and r["item"] == v.item,
            "Mismatched item",
        )
        require(
            isinstance(r["answers"], list)
            and len(r["answers"]) == 1 + (v.role == "C")
            and all(
                a in ("same", "different", "unknown", "invalid") for a in r["answers"]
            ),
            "Invalid answer options",
        )
        require(
            all(
                type(r[k]) is int and r[k] >= 0
                for k in ("active", "wall", "first", "edits", "pauses")
            )
            and 0 < r["first"] <= r["active"] <= r["wall"],
            "Invalid timing",
        )
    return trial.merge(pd.DataFrame(records), on="item", validate="one_to_one")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for key in ("locked", "tracks", "frames", "toolkit-zip", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    t = locked(a.locked)
    labels = held_reference(t["roster"], a.tracks, a.toolkit_zip, VIDEOS)
    build(t, labels, a.frames, a.tracks, a.out)
