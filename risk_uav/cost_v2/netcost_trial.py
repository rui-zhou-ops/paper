"""Matched old-scene event sampling with no reference labels or review answers."""

from pathlib import Path
from argparse import ArgumentParser
from itertools import combinations
from proximal_trial import (
    OLD,
    read_locked,
    PUBLIC as PRE,
    read_trial,
    view,
    raw,
    PAIR,
    require,
    seal,
    np,
    pd,
)

PUBLIC = Path(__file__).parent / "results/netcost"
BATCHES = (19, 20, 21, 22)


def trial(base):
    return read_locked(base / "trial", PUBLIC / "trial")["trial"]


def candidates(base):
    root = base.parent / "node22"
    earlier = read_trial(root)
    for i in BATCHES:
        path = base.parent / f"node{i}"
        t = view(root, i)
        read_locked(root / f"evidence{i}", PRE / f"evidence{i}")
        if i == 22:
            read_locked(root / "locked", PRE)
        f = read_locked(root / "pred" / f"node{i}", PRE / "pred" / f"node{i}")
        previous = [earlier]
        if i in OLD:
            previous.append(
                read_locked(path / "trial", OLD[i].PUBLIC / "trial")["trial"]
            )
        seen = set()
        for q in previous:
            seen.update(zip(q.seq, q.target))
            seen.update(zip(q.seq, q.other))
        auto = set()
        for m, z in [("joint", f["choices"]), ("fixed2", t["automatic"])]:
            selected = z[z.method == m]
            auto.update(zip(selected.seq, selected.new))
        x = raw(t).merge(f["probs"][PAIR + ["joint"]], on=PAIR, validate="one_to_one")
        ends = t["spans"].set_index(["seq", "track"])["last"]
        for (s, k), g in x.groupby(["seq", "new"]):
            keys = {(s, j) for j in [k, *g.old]}
            if (
                not 2 <= len(g) <= 4
                or not g.eligible.all()
                or keys & seen
                or (s, k) in auto
            ):
                continue
            a, j = [
                g.sort_values([col, "old"], ascending=[False, True])
                for col in ["score", "joint"]
            ]
            stop = ends.loc[s, j.old.iloc[0]]
            depth = sum(ends.loc[s, r] < stop for r in g.old)
            yield dict(
                seq=s,
                node=i,
                target=k,
                keys=keys,
                changed=int(a.old.iloc[0] != j.old.iloc[0]),
                n=len(g),
                score=a.old.tolist(),
                joint=j.old.tolist(),
                ends={r: ends.loc[s, r] for r in g.old},
                p=j.joint.max(),
                width=j.new_size.iloc[0],
                cost=j.joint.max() * depth,
            )


def select(base):
    pool = list(candidates(base))
    pairs = []
    for a, b in combinations(pool, 2):
        if a["changed"] != b["changed"] or a["n"] != b["n"] or a["keys"] & b["keys"]:
            continue
        diff = (
            0.25 * (a["seq"] != b["seq"])
            + abs(a["p"] - b["p"])
            + 0.18 * abs(a["width"] - b["width"])
        )
        gain = min(a["cost"], b["cost"]) + 0.25 * max(a["cost"], b["cost"])
        pairs.append((diff - gain, a, b))
    chosen = []
    seen = set()
    for kind in [1, 0, 0, 1, 0] * 2:
        ok = [
            r
            for r in pairs
            if r[1]["changed"] == kind and not (r[1]["keys"] | r[2]["keys"]) & seen
        ]

        def key(r):
            return r[0] + 0.45 * sum(
                h["seq"] == z["seq"] for v in chosen for h in v for z in r[1:]
            )

        _, a, b = min(ok, key=key)
        chosen.append([a, b])
        seen |= a["keys"] | b["keys"]
    rng = np.random.default_rng(2301)
    groups = []
    for ix in rng.permutation(10):
        groups.extend([chosen[ix][j] for j in rng.permutation(2)])
    # Randomize early placement separately in the two pre-treatment strata.
    first = set()
    for kind in [0, 1]:
        ids = [k for k in range(10) if groups[2 * k]["changed"] == kind]
        first.update(rng.choice(ids, len(ids) // 2, replace=False))
    # No recall cue from answer, arm, confidence or initial order during QA.
    qa = np.r_[rng.permutation(10), 10 + rng.permutation(10)]
    records = []
    for k, g in enumerate(groups):
        arm = "joint" if (k // 2 in first) == (k % 2 == 0) else "score"
        order = g[arm]
        random_order = rng.permutation(sorted(order)).tolist()
        for j, v in enumerate(order):
            records.append(
                dict(
                    group=k + 1,
                    pair=k // 2 + 1,
                    node=g["node"],
                    seq=g["seq"],
                    target=g["target"],
                    other=v,
                    last=g["ends"][v],
                    position=j + 1,
                    arm=arm,
                    changed=g["changed"],
                    qa=int(qa[k]) + 1,
                    card=random_order.index(v) + 1,
                )
            )
    result = pd.DataFrame(records)
    require(
        len(seen) == len(result) + 20 and result.seq.nunique() >= 6,
        "Insufficient disjoint tasks",
    )
    return result


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--base", type=Path, required=True)
    b = p.parse_args().base
    data = select(b)
    print(data.groupby(["changed", "arm"]).agg({"seq": "nunique", "target": "size"}))
    print(data.seq.nunique(), "scenes", data.groupby("group").size().tolist())
    seal(dict(trial=data), b / "trial")
