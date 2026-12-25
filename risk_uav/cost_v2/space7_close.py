"""Exhaustive cover enumeration for unsettled tail counts, with independent lower bounds."""

from space7_count import (
    incidence,
    load,
    inputs,
    Path,
    sys,
    np,
    read,
    hashed,
    save,
    PUBLIC,
    guard,
    pd,
)
from space7_bound import certify
from itertools import combinations


def enumerate_sets(M, budget):
    # Removing any feasible set of violations must hit every witness.
    edges = [set(M[i].indices) for i in range(M.shape[0])]
    sets = set()

    def walk(E, left, S):
        if not E:
            for add in combinations(set(range(M.shape[1])) - S, left):
                sets.add(tuple(sorted(S.union(add))))
        elif left:
            for i in min(E, key=len):
                walk([x for x in E if i not in x], left - 1, S | {i})

    walk(edges, budget, set())
    return sorted(sets)


def run(prior, risk, out):
    guard(out)
    _, u = load(prior, risk)
    c = read(out / "counts.csv")
    vals = {g[1]: g[3:] for g in inputs(u)}
    stats = []
    for row in c[c.lb < c.ub].itertuples():
        y, t = vals[row.path]
        M = incidence(y, t, row.threshold)
        covers = enumerate_sets(M, row.ub - 1)
        failed = 0
        low = np.inf
        for sel in covers:
            keep = np.ones(len(y), bool)
            keep[list(sel)] = False
            lb, ub, _, status, _ = certify(y[keep], t[keep], steps=12)
            low = min(lb, low)
            failed += int(lb <= row.threshold)
        if not failed:
            c.loc[row.Index, "lb"] = row.ub
        stats.append(
            dict(
                budget=row.ub - 1,
                threshold=row.threshold,
                checked=len(covers),
                unresolved=failed,
                min_subsequence_lower=float(low) if covers else None,
            )
        )
    save(out / "closed.csv", c)
    save(
        PUBLIC / "close.json",
        dict(
            extra=hashed(PUBLIC / "extra.json"),
            closed=hashed(out / "closed.csv"),
            audit=stats,
        ),
    )
    print(stats)
    print(c.groupby("threshold")[["packed", "lb", "ub"]].sum())


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
