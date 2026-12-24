"""Post hoc audit of inherited video quotas, ignoring predictive loss. No decisions."""

from argparse import ArgumentParser
from pathlib import Path

import pandas as pd

from capacity import check, profile, write_new
from motion25_eval import ARCHIVE
from motion25_fit import development


def emit(root, evidence, out):
    data, v = development(root, evidence)
    old = pd.read_csv(ARCHIVE / "by_video.csv")
    quota = old[old.method == "fixed2"].set_index("seq").auto
    rows = []
    for node, (t, _) in data.items():
        for s in t["roster"].seq:
            g = v[v.seq == s]
            bad = {(r.old, r.new): int(not r.strict_ok) for r in g.itertuples()}
            cost = profile(bad)
            for n, f in enumerate(cost):
                rows.append(
                    {
                        "node": node,
                        "seq": s,
                        "fixed": int(quota[s]),
                        "volume": n,
                        "mandatory": f,
                    }
                )
    write_new(out, {"curves": rows})


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("root", "evidence", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    check(args.out.name == "quota", "Use a new quota directory")
    emit(args.root, args.evidence, args.out)
