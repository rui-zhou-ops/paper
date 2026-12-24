"""Certificate for the minimum number of link losses that would have to change.

Theoretical support of a perturbation. Never replaces or exports any probability.
"""

from argparse import ArgumentParser
from bisect import bisect_right
from pathlib import Path

from capacity import PUBLIC, LIMIT, check, frontier, read, write_new


def distance(curves, target, *, construct):
    """Lower bound even allowing extra links, or sufficient bound on a fixed graph.

    For t requested links one can keep at most q, where F(q) <= t * LIMIT.
    A q-matching always extends to size t without moving those q edges if
    t+q <= maximum cardinality. For q=t no extension is needed.
    """
    dp = {0: (0, ())}
    for f in curves:
        m = len(f) - 1
        local = []
        for t in range(min(m, target) + 1 if construct else target + 1):
            q = min(t, bisect_right(f, t * LIMIT) - 1)
            if construct and q < t:
                q = min(q, m - t)
            local.append((t, q))
        nxt = {}
        for n, (d, path) in dp.items():
            for t, q in local:
                if n + t > target:
                    break
                proposed = (d + t - q, path + ((t, q),))
                if n + t not in nxt or proposed < nxt[n + t]:
                    nxt[n + t] = proposed
        dp = nxt
    return dp.get(target)


def compute():
    data = read(PUBLIC / "profiles/curves.csv")
    history = read(PUBLIC / "analysis/history.csv")
    summary, proof = [], []
    for node in (24, 25):
        target = int(next(r["target"] for r in history if int(r["node"]) == node))
        for stage in ("eligible", "frozen"):
            rows = [r for r in data if r["node"] == str(node) and r["stage"] == stage]
            ids = sorted({r["seq"] for r in rows})
            curves = [
                [int(r["pred_ticks"]) for r in rows if r["seq"] == s] for s in ids
            ]
            _, pool = frontier(curves)
            lower, _ = distance(curves, target, construct=False)
            upper, allocation = distance(curves, target, construct=True)
            pooled = max(0, target - (bisect_right(pool, target * LIMIT) - 1))
            check(
                pooled <= lower <= upper and sum(t for t, _ in allocation) == target,
                "Bounds",
            )
            summary.append(
                dict(
                    node=node,
                    stage=stage,
                    target=target,
                    pooled_lower=pooled,
                    video_lower=lower,
                    video_upper=upper,
                    exact=int(lower == upper),
                )
            )
            for seq, f, (t, q) in zip(ids, curves, allocation, strict=True):
                m = len(f) - 1
                check(
                    0 <= q <= t <= m and f[q] <= t * LIMIT and (q == t or q + t <= m),
                    "Extension",
                )
                proof.append(
                    dict(
                        node=node,
                        stage=stage,
                        seq=seq,
                        matching=m,
                        requested=t,
                        unchanged=q,
                        changes=t - q,
                        unchanged_loss_ticks=f[q],
                        budget_ticks=t * LIMIT,
                    )
                )
    return dict(bounds=summary, extension=proof)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument(
        "--out", type=Path, help="New directory. Omit to check released tables."
    )
    args = p.parse_args()
    tables = compute()
    if args.out:
        write_new(args.out, tables)
    else:
        for name, rows in tables.items():
            check(
                [{k: str(v) for k, v in r.items()} for r in rows]
                == read(PUBLIC / "distance" / (name + ".csv")),
                name,
            )
    for row in tables["bounds"]:
        print(row)
