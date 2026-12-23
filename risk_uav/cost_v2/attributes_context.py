"""Post hoc sensitivity to context, without changing the frozen decisions."""

import argparse
from pathlib import Path

from attributes_model import endpoints
from attributes_eval import locked, held_reference, VIDEOS, PAIR, write, pd, require


def run(root, archive, flags=None):
    t = locked(root / "locked")
    labels = held_reference(t["roster"], root / "front", archive, VIDEOS)
    data = t["attributes"].merge(labels, on=PAIR, validate="one_to_one")
    wide = endpoints(root / "wide", root / "front", VIDEOS)
    data["weak"] = data.old_weak | data.new_weak
    data["wider"] = [
        wide[r.seq, r.old, "tail"].weak or wide[r.seq, r.new, "head"].weak
        for r in data.itertuples()
    ]
    table = (
        data.groupby(["audit", "weak", "wider"]).size().rename("edges").reset_index()
    )
    out = dict(posthoc_context=table)
    if flags is not None:
        cases = pd.read_csv(flags)
        require(
            len(cases) == 2 and set(cases.seq) == {"M0704"}, "Unexpected prior checks"
        )
        old = endpoints(root / "wide", root.parent / "node15/front", ["M0704"])
        out["posthoc_context_prior"] = pd.DataFrame(
            [
                dict(
                    suspected=len(cases),
                    flagged=sum(
                        int(old[r.seq, r.old, "tail"].weak) for r in cases.itertuples()
                    ),
                )
            ]
        )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "toolkit-zip", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--flags", type=Path)
    a = p.parse_args()
    write(run(a.root, a.toolkit_zip, a.flags), a.out)
