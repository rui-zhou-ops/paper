"""25N. Post-seal label-free bounds for arbitrary positive projection weights."""

from argparse import ArgumentParser
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from capacity import LIMIT, check, profile, write_new
from evid25_core import BASE, HEADS, envelope, interval, project, tag
from nest25_core import cap, pack
from select25_freeze import KEY, read_scores, roster
from select25_opt import price


def intervals(z, w, pa, pb, t):
    # Use the exact rational values of the stored binary floats, not a lambda grid.
    hit = interval(tuple(map(Fraction, z)), tuple(map(Fraction, w)), Fraction(str(t)))
    first = hit is not None and hit[0] == 0
    last = hit is not None and hit[1] == 1
    check((pa >= t) == first and (pb >= t) == last, "Projection threshold")
    if first:
        return "always" if last else "lost"
    return "enter" if last else "never" if hit is None else "interior"


def analyze(s, z, vol, r):
    rows = defaultdict(list)
    for a in BASE:
        b = tag(a, "W")
        mode, raw = ("relative", "UE") if "E" in a else ("plain", "U")
        u = s[[raw + "_" + h for h in HEADS]].copy()
        if "R" in a:
            u[raw + "_direct"] = z[mode + "_rank"]
        for x in r.itertuples():
            ids = s.index[s.seq.eq(x.seq)]
            triples = u.loc[ids].to_numpy()
            weights = z.loc[ids, [mode + "_" + h for h in HEADS]].to_numpy()
            initial = s.loc[ids, [a + "_" + h for h in HEADS]].to_numpy()
            final = s.loc[ids, [b + "_" + h for h in HEADS]].to_numpy()
            counts = {
                t: dict.fromkeys(("always", "lost", "enter", "interior", "never"), 0)
                for t in (0.5, 0.9)
            }
            for t, w, i, f in zip(triples, weights, initial, final, strict=True):
                check(
                    tuple(i) == project(t, (1, 1, 1)) and tuple(f) == project(t, w),
                    "Projection alignment",
                )
                for line, cnt in counts.items():
                    cnt[intervals(t, w, i[2], f[2], line)] += 1
            for line, cnt in counts.items():
                rows["crossings"].append(
                    dict(node=x.node, seq=x.seq, before=a, after=b, line=line, **cnt)
                )
            pairs = [(i.old, i.new) for i in s.loc[ids].itertuples()]
            low, high, lo, hi = envelope(dict(zip(pairs, triples, strict=True)))
            same = pack(dict(zip(pairs, initial[:, 2], strict=True)))["frozen"]
            end = pack(dict(zip(pairs, final[:, 2], strict=True)))["frozen"]
            check(
                low.keys() <= same.keys() <= high.keys()
                and low.keys() <= end.keys() <= high.keys(),
                "Graph inclusion",
            )
            rec = vol[vol.seq.eq(x.seq)].set_index("method").auto
            k = cap(
                profile(
                    {
                        e: price(s.at[i, b + "_direct"])
                        for e, i in zip(pairs, ids, strict=True)
                        if e in same
                    }
                )
            )
            rows["envelope"].append(
                {
                    "node": x.node,
                    "seq": x.seq,
                    "before": a,
                    "after": b,
                    "lower": cap(lo),
                    "upper": cap(hi),
                    "equal": rec[a],
                    "weighted": rec[b],
                    "repriced": k,
                    "removed": len(same.keys() - end.keys()),
                    "restored": len(end.keys() - same.keys()),
                    "direct_up": int((final[:, 2] > initial[:, 2]).sum()),
                    "direct_down": int((final[:, 2] < initial[:, 2]).sum()),
                }
            )
            for bound, curve in (("lower", lo), ("upper", hi)):
                for j, c in enumerate(curve):
                    rows["certificates"].append(
                        {
                            "seq": x.seq,
                            "before": a,
                            "bound": bound,
                            "k": j,
                            "cost": str(c),
                            "feasible": int(c <= j * LIMIT),
                        }
                    )
    return rows


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    run = p.parse_args().run
    s = read_scores(run / "fit/scores.csv")
    z = read_scores(run / "fit/latent.csv")
    d = read_scores(run / "sealed/decisions.csv")
    check(d[KEY].equals(s[KEY]) and s[KEY].equals(z[KEY]), "Sealed")
    write_new(
        run / "report/bounds",
        analyze(s, z, read_scores(run / "sealed/volumes.csv"), roster()),
    )
