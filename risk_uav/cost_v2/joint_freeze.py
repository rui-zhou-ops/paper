"""Freeze node 17 actions without opening the two reference tracks."""

from pathlib import Path
import argparse
from attributes_freeze import legacy_tables, choices, estimate, seal, read_locked, RES
from joint_model import VIDEOS, extend, PAIR, EVENT, np, pd, packing, require
from attributes_eval import cost_seconds

PUBLIC = RES / "joint"
ARMS = ("primary", "dense")


def locked(folder, arm):
    return read_locked(folder, PUBLIC / arm)


def reuse(x):
    """Disjoint reusable validity requests on remaining comparisons."""
    old = pd.read_csv(RES / "attributes/observed/validation.csv").set_index("weak")
    timing = pd.read_csv(RES / "attributes/observed/time_cost.csv").set_index("group")
    rows = []
    for s, v in x[x.manual & ~x.foldable].groupby("seq"):
        jobs = []
        for col, side, flag in [
            ("old", "tail", "old_weak"),
            ("new", "head", "new_weak"),
        ]:
            for k, d in v.groupby(col):
                require(d[flag].nunique() == 1, "Nonconstant endpoint")
                if len(d) < 2 or not d[flag].iloc[0]:
                    continue
                p = old.loc[True, "other_weighted_share"]
                cost = timing.loc["weak", "mean_s"]
                jobs.append(
                    dict(
                        seq=s,
                        side=side,
                        track=k,
                        degree=len(d),
                        expected_s=p * len(d) * cost_seconds() - cost,
                        seconds=cost,
                        slots=list(d.index),
                    )
                )
        if not jobs:
            continue
        gains = np.array([z["expected_s"] for z in jobs])
        seconds = np.array([z["seconds"] for z in jobs])
        picked = packing(
            [z.pop("slots") for z in jobs],
            seconds,
            0.20 * len(v) * cost_seconds(),
            gains,
        )
        rows.extend(dict(**z, chosen=i in picked) for i, z in enumerate(jobs))
    return pd.DataFrame(
        rows,
        columns=["seq", "side", "track", "degree", "expected_s", "seconds", "chosen"],
    )


def freeze(base, arm):
    root = base.parent
    folder = base if arm == "primary" else base / arm
    t = legacy_tables(
        folder / "front", root / "node15/dev.npz", VIDEOS, keep_scores=True
    )
    attr, graphs, spans, _ = estimate(
        root,
        root / "node16/views",
        root / "node16/development.npz",
        videos=VIDEOS,
        target=folder,
    )
    require(
        spans.equals(t["spans"])
        and len(attr) == len(t["graph"]) == len(attr.merge(t["graph"], on=PAIR)),
        "Different candidate graph",
    )
    t["automatic"] = pd.concat(
        [t["automatic"], choices(graphs, attr, t["automatic"])], ignore_index=True
    )
    x = extend(base, folder, t, graphs, attr)
    t["reuse"] = reuse(x)
    print(
        arm,
        len(x),
        x.groupby("seq")[
            [
                "manual",
                "road_conflict",
                "conflict",
                "foldable",
                "first",
                "zone",
                "flow",
                "line",
                "div",
                "aux",
            ]
        ]
        .sum()
        .to_string(),
    )
    print(t["automatic"].method.value_counts().to_string())
    print("foldable", x[x.foldable].groupby(EVENT).ngroups)
    seal(t, folder / "locked")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", required=True, type=Path)
    p.add_argument("--arm", choices=ARMS, required=True)
    a = p.parse_args()
    freeze(a.base, a.arm)
