"""Recover original pair scores and check their top ranks against published locks."""

from pathlib import Path
import argparse
from road_register import roster, HERE, SOURCES
from paths_freeze import locked
from strata import predict, EVENT, PAIR, require, pd, np


def sealed(root, node):
    return locked(
        root / f"node{node}" / ("sealed" if node == 14 else "locked"),
        HERE / "results" / SOURCES[node],
    )


def baseline(root):
    scores = []
    for node, v in roster().groupby("node"):
        t = sealed(root, node)
        x, _ = predict(root / f"node{node}/front", dict(zip(v.seq, v.frames)))
        x = x[PAIR + ["score"]]
        a = t["pool"]
        a = a[a.seq.isin(v.seq)]
        top = x.sort_values(
            [*EVENT, "score", "old"], ascending=[True, True, True, False, True]
        ).drop_duplicates(EVENT)
        check = top.merge(a, on=PAIR, validate="one_to_one")
        require(
            len(check) == len(top) == len(a)
            and np.allclose(check.score_x, check.score_y, rtol=1e-9, atol=1e-12),
            "Different ranking",
        )
        print(node, len(x), len(top), flush=True)
        scores.append(x)
    return pd.concat(scores, ignore_index=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    baseline(a.root).to_csv(a.out, index=False, mode="x", lineterminator="\n")
