"""25N. Seal the roster of real decisions without any outcome input."""

from argparse import ArgumentParser
from pathlib import Path

import pandas as pd

from capacity import LIMIT, check
from evid25_core import ARMS, HEADS
from nest25_freeze import decide
from select25_freeze import KEY, read_scores, roster, save


def validate(s, r):
    columns = {a + "_" + h for a in ARMS for h in HEADS}
    check(set(s) == set(KEY) | columns, "Unapproved fields")
    check(
        len(s) == 5510
        and not s.duplicated(KEY).any()
        and set(s.seq) == set(r[r.events.gt(0)].seq)
        and s.node.equals(s.seq.map(r.set_index("seq").node)),
        "Roster",
    )
    check(all(s[c].between(0, 1).all() for c in columns), "Score range")
    for a in ARMS:
        c, y, p = (s[a + "_" + h] for h in HEADS)
        if not a.startswith("U"):
            check(((c >= y) & (y >= p)).all(), "Ordered")


def freeze(s, r):
    validate(s, r)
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
    return {
        "decisions": chosen,
        "volumes": pd.DataFrame(volumes),
        "curves": pd.DataFrame(curves),
    }


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    run = p.parse_args().run
    save(run / "sealed", freeze(read_scores(run / "fit/scores.csv"), roster()))
