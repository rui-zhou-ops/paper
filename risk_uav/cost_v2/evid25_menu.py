"""25N. Post hoc graph-only bounds for mixing predictions, never released for assignment."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

from capacity import LIMIT, check, profile, write_new
from evid25_core import BASE, envelope
from nest25_core import cap, pack
from select25_freeze import KEY, read_scores, roster


def sandwich(triples):
    """Upper graph from an enclosing box. Lower certificate with direct-dominant weights."""
    box = {
        e: (min(min(z) for z in vs), min(min(z) for z in vs), max(z[2] for z in vs))
        for e, vs in triples.items()
    }
    mx = {e: z[2] for e, z in box.items()}
    _, _, _, hi = envelope(box)
    # No decisions. Verify that the t -> 0+ construction can keep a strict
    # budget even after worst-case rounding and preserve the screened graph.
    lower = {e: max(0, p - 2e-6) for e, p in mx.items()}
    union = pack(mx)
    keep = pack(lower)
    check(keep["screen"].keys() == union["screen"].keys(), "Screen gap")
    # One extra unit at the 15th decimal as rounding margin.
    lo = profile({e: c + 10**5 for e, c in keep["frozen"].items()})
    check(cap(lo) <= cap(hi), "Certificate order")
    return lo, hi


def reports(s, z, r):
    out = defaultdict(list)
    for x in r.itertuples():
        ids = s.index[s.seq.eq(x.seq)]
        keys = [(a.old, a.new) for a in s.loc[ids].itertuples()]
        triples = {}
        for a in BASE:
            raw, mode = ("UE", "relative") if "E" in a else ("U", "plain")
            c = s.loc[ids, raw + "_known"]
            y = s.loc[ids, raw + "_same"]
            p = z.loc[ids, mode + "_rank"] if "R" in a else s.loc[ids, raw + "_direct"]
            triples[a] = list(zip(c, y, p, strict=True))
        for menu in (*BASE, "edge"):
            use = BASE if menu == "edge" else [menu]
            pool = {e: [triples[a][i] for a in use] for i, e in enumerate(keys)}
            lo, hi = sandwich(pool)
            out["menu"].append(
                {
                    "node": x.node,
                    "seq": x.seq,
                    "menu": menu,
                    "lo": cap(lo),
                    "hi": cap(hi),
                }
            )
            for bound, curve in (("lo", lo), ("hi", hi)):
                k = cap(curve)
                for j in (k, k + 1):
                    out["endpoints"].append(
                        {
                            "seq": x.seq,
                            "menu": menu,
                            "bound": bound,
                            "k": j,
                            "cost": str(curve[j]) if j < len(curve) else "",
                            "feasible": int(j < len(curve) and curve[j] <= j * LIMIT),
                        }
                    )
    return out


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    run = p.parse_args().run
    s = read_scores(run / "fit/scores.csv")
    z = read_scores(run / "fit/latent.csv")
    check(
        s[KEY].equals(z[KEY])
        and s[KEY].equals(read_scores(run / "sealed/decisions.csv")[KEY]),
        "Seal",
    )
    write_new(run / "report/menu", reports(s, z, roster()))
