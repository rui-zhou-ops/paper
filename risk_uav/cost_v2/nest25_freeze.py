"""25M. No access to training labels or development cache in this program."""

from argparse import ArgumentParser
from pathlib import Path

import pandas as pd

from capacity import LIMIT, check
from nest25_core import ARMS, EVENTS, STEPS, optimum, pack
from select25_freeze import KEY, read_scores, roster, save


def validate(s, inner, r):
    names = {a + "_" + e for a in ARMS for e in EVENTS}
    names.update(a + "_" + e for a in ARMS if a.startswith("C") for e in STEPS)
    check(
        set(s) == set(KEY) | names and set(inner) == set(KEY) | {"p", "held"},
        "Unapproved fields",
    )
    check(
        len(s) == 5510
        and not s.duplicated(KEY).any()
        and set(s.seq) == set(r[r.events.gt(0)].seq)
        and s.node.equals(s.seq.map(r.set_index("seq").node)),
        "Roster",
    )
    check(
        all(s[f].between(0, 1).all() for f in names) and inner.p.between(0, 1).all(),
        "Scores",
    )
    check(
        set(inner.held) == set(r.node) and not (inner.node == inner.held).any(),
        "Inner exclusion",
    )
    for held, g in inner.groupby("held"):
        check(
            g[KEY]
            .reset_index(drop=True)
            .equals(s.loc[s.node.ne(held), KEY].reset_index(drop=True)),
            "Transport rows",
        )
    for a in ARMS:
        q, y, p = (s[a + "_" + e] for e in EVENTS)
        if a[0] != "A":
            check(((p <= y) & (y <= q)).all(), "Order")
        if a[0] == "C":
            x, h, t = (s[a + "_" + e] for e in STEPS)
            check(x.equals(q) and (x * h).equals(y) and (y * t).equals(p), "Chain")


def decide(d, p):
    by = {(x.old, x.new): x.Index for x in d.itertuples()}
    check(len(by) == len(d), "Duplicate endpoints")
    g = pack({e: p.at[ix] for e, ix in by.items()})
    w = g["frozen"]
    path, costs = optimum(w)
    return [by[e] for e in path], costs, {k: len(v) for k, v in g.items()}


def freeze(s, inner, r):
    validate(s, inner, r)
    chosen = s[KEY].copy()
    curves = []
    volumes = []
    for a in ARMS:
        chosen[a] = False
        for x in r.itertuples():
            ix, costs, size = decide(s[s.seq.eq(x.seq)][KEY], s[a + "_direct"])
            chosen.loc[ix, a] = True
            volumes.append(dict(method=a, node=x.node, seq=x.seq, auto=len(ix), **size))
            for k, c in enumerate(costs):
                curves.append(
                    {
                        "method": a,
                        "seq": x.seq,
                        "k": k,
                        "cost": str(c),
                        "feasible": int(c <= k * LIMIT),
                    }
                )
    inside = inner.copy()
    inside["selected"] = False
    for _, d in inner.groupby(["held", "seq"]):
        ix, _, _ = decide(d[KEY], d.p)
        inside.loc[ix, "selected"] = True
    return {
        "decisions": chosen,
        "inner": inside,
        "volumes": pd.DataFrame(volumes),
        "curves": pd.DataFrame(curves),
    }


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    run = p.parse_args().run
    save(
        run / "sealed",
        freeze(
            read_scores(run / "fit/scores.csv"),
            read_scores(run / "fit/inner.csv"),
            roster(),
        ),
    )
