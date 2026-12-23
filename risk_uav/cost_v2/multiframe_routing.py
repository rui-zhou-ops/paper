"""Post-score exploration: split off two-observation heads with auxiliary continuity."""

from argparse import ArgumentParser
from pathlib import Path
from context import load, frames
from multiframe_freeze import frozen, read_queue, balanced, pd, np, require
from multiframe_reference import unique
from multiframe_eval import write, evidence
from unify_overlap import tracks


def signals(base, frame):
    # Only detector outputs. No annotation or waitlist decisions are used as predictors.
    suggestions = set()
    for s, g in frame[frame.layer.eq("short")].groupby("seq"):
        folder = base / "front" / s
        by, _ = tracks(folder)
        path = folder / "byte.txt"
        if not path.stat().st_size:
            continue
        byte = {
            f: {int(r[1]): r[2:6] for r in d} for f, d in frames(load(path)).items()
        }
        for r in g.itertuples():
            times = sorted(by[r.i])
            if len(times) != 2:
                continue
            ids = [unique(by[r.i][f], byte.get(f, {}), 0.30) for f in times]
            if ids[0] is None or ids[0] != ids[1]:
                continue
            for end, step in ((times[0], -1), (times[1], 1)):
                extra = [end + step * k for k in (1, 2, 3)]
                if not set(extra).intersection(by[r.j]) and all(
                    ids[0] in byte.get(t, {}) for t in extra
                ):
                    suggestions.add((s, r.i, r.j))
    return suggestions


def compare(base):
    q = read_queue(base)
    d = q["pool"].copy()
    signal = signals(base, d)
    d.loc[
        [r.role == "link" and (r.seq, r.i, r.j) in signal for r in d.itertuples()],
        "layer",
    ] = "two_aux"
    allocated = []
    for s, g in d.groupby("seq"):
        for pct in (10, 20, 30):
            cap = int(g.price.sum() * 1000 * pct / 100)
            take, _, _ = balanced(g, cap)
            v = g.iloc[take]
            require(
                len(v) * 2 == len(set(v.i) | set(v.j))
                and v.price.sum() * 1000 <= cap + 1e-6,
                "Infeasible",
            )
            allocated.append(v.assign(method="extra_quota", pct=pct))
    choices = pd.concat(
        [*allocated, q["allocation"].query("method=='stratified'")], ignore_index=True
    )
    ref = evidence(base)[0]
    out = []
    keys = ["role", "seq", "i", "j"]
    for (pct, m), g in choices.groupby(["pct", "method"]):
        x = g.merge(ref, on=keys, validate="one_to_one")
        require(len(x) == len(g), "Changed comparison")
        out.append(
            dict(
                pct=pct,
                method=m,
                checks=len(x),
                estimated_s=x.price.sum(),
                pool_aux=len(signal),
                flagged=sum(
                    r.role == "link" and (r.seq, r.i, r.j) in signal
                    for r in x.itertuples()
                ),
                two=x.length.eq("two").sum(),
                strict_same=x.original.eq("correct").sum(),
                strict_different=x.original.eq("wrong").sum(),
                window=x.window.isin(["correct", "wrong"]).sum(),
                new_same=(x.window.eq("unknown") & x.enhanced.eq("correct")).sum(),
                new_different=(x.window.eq("unknown") & x.enhanced.eq("wrong")).sum(),
                remaining=x.enhanced.eq("unknown").sum(),
            )
        )
    return dict(exploration=pd.DataFrame(out))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(compare(a.base), a.out)
