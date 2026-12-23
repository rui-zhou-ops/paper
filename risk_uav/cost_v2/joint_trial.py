"""Freeze randomised within-video comparisons without reference identities."""

from pathlib import Path
import argparse
from itertools import combinations
from joint_freeze import locked, PUBLIC, ARMS, EVENT, pd, np, packing, require
from paths_freeze import seal, locked as read_locked


def design(tables):
    rng = np.random.default_rng(1701)
    jobs = []
    for arm, t in tables.items():
        x = t["attributes"]
        for (s, start, k), d in x[x.manual].groupby(EVENT):
            if not d.foldable.any() or not 2 <= len(d) <= 4:
                continue
            tracks = {(arm, s, i) for i in [k, *d.old]}
            slots = tracks | {("time", s, tick) for tick in range(start, start + 4)}
            jobs.append(
                dict(
                    arm=arm,
                    seq=s,
                    new=k,
                    start=start,
                    n=len(d),
                    folded=int(d.foldable.sum()),
                    peak=d.joint_p.max(),
                    slots=slots,
                )
            )
    choices = []
    for a, b in combinations(jobs, 2):
        if a["arm"] != b["arm"] or a["seq"] != b["seq"] or a["slots"] & b["slots"]:
            continue
        cost = (
            4 * abs(a["n"] - b["n"])
            + 2 * abs(a["folded"] - b["folded"])
            + abs(a["peak"] - b["peak"])
        )
        choices.append(
            (
                a,
                b,
                10000 * (1 + 12 * (a["arm"] == "primary")) - cost,
                sorted(a["slots"] | b["slots"]),
            )
        )
    take = packing(
        [z[3] for z in choices], np.ones(len(choices)), 12, [z[2] for z in choices]
    )
    trial = []
    for pair, i in enumerate(take, 1):
        for q, ui in zip(choices[i][:2], rng.permutation(["full", "fold"])):
            trial.append(
                dict(
                    pair=pair,
                    ui=ui,
                    **{k: q[k] for k in ("arm", "seq", "new", "start", "n", "folded")}
                )
            )
    require(len(trial) >= 2, "No disjoint pair")
    d = pd.DataFrame(trial).iloc[rng.permutation(len(trial))].reset_index(drop=True)
    d.insert(0, "item", np.arange(1, len(d) + 1))
    rows = []
    for r in d.itertuples():
        g = tables[r.arm]["attributes"]
        v = g[g.seq.eq(r.seq) & g.new.eq(r.new)].sort_values(
            ["foldable", "joint_p", "old"], ascending=[True, False, True]
        )
        for rank, z in enumerate(v.itertuples(), 1):
            rows.append(dict(item=r.item, rank=rank, old=z.old, optional=z.foldable))
    return dict(trial=d, options=pd.DataFrame(rows))


def read_trial(base):
    return read_locked(base / "trial", PUBLIC / "trial")


def inputs(base):
    return {
        a: locked((base if a == "primary" else base / a) / "locked", a) for a in ARMS
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    a = p.parse_args()
    t = design(inputs(a.base))
    print(
        t["trial"].groupby(["arm", "seq", "ui"])[["n", "folded"]].agg(["size", "sum"])
    )
    seal(t, a.base / "trial")
