"""25N. Independent budget proof dropping conflicts and bridge filtering."""

from argparse import ArgumentParser
from pathlib import Path

from capacity import LIMIT, check, write_new
from select25_fit import data
from select25_freeze import KEY, read_scores, roster
from select25_opt import price


def relaxed(costs, success):
    check(len(costs) == len(success), "Budget alignment")
    good = sorted(c - LIMIT for c, ok in zip(costs, success, strict=True) if ok)
    subsidy = sum(
        max(0, LIMIT - c) for c, ok in zip(costs, success, strict=True) if not ok
    )
    current = -subsidy
    k = 0
    for item in good:
        if current + item > 0:
            break
        current += item
        k += 1
    return {
        "available": len(good),
        "ceiling": k,
        "credit": str(subsidy),
        "remaining": str(-current),
        "next_cost": str(good[k]) if k < len(good) else "",
    }


def certificate(v, s, z, r):
    rows = []
    for x in r.itertuples():
        ix = s.index[s.seq.eq(x.seq)]
        mx = (
            s.loc[ix, ["U_direct", "UE_direct"]]
            .join(z[["plain_rank", "relative_rank"]])
            .max(axis=1)
        )
        # Even the original probability screen is relaxed here.
        rows.append(
            dict(
                seq=x.seq,
                node=x.node,
                **relaxed(list(map(price, mx)), v.loc[ix, "strict_ok"].tolist()),
            )
        )
    return rows


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("k", "run"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    s = read_scores(a.run / "fit/scores.csv")
    z = read_scores(a.run / "fit/latent.csv")
    d = read_scores(a.run / "sealed/decisions.csv")
    v = data(a.k)
    check(all(t[KEY].equals(v[KEY]) for t in (s, z, d)), "Aligned")
    write_new(a.run / "report/credit", {"credit": certificate(v, s, z, roster())})
