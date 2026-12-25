"""Bound the true worst 3-observation radius with original motion grid and exact checks."""

from space16_front import *
from itertools import combinations, chain
from math import comb, ceil

D = 10000


def bound(y, h, keep, V=30, A=8):
    gone = tuple(sorted(set(range(len(y))) - set(keep)))
    q, _, u, _, w = cone(y, h, V, A, gone, slack=1e-8)
    hi = int(ceil(u * D + 1e-4))
    bad = score(q, y, h, V, A, hi, D)
    if bad is None or set(bad) & set(keep):
        for slack in (1e-7, 1e-6, 1e-5):
            q, _, u, _, w = cone(y, h, V, A, gone, slack=slack)
            hi = int(ceil(u * D + 1e-4))
            bad = score(q, y, h, V, A, hi, D)
            if bad is not None and not set(bad) & set(keep):
                break
    assert bad is not None and not set(bad) & set(keep), (len(y), min(h), hi)
    lo = max(0, hi - 2)
    while lo and not separate(y, h, V, A, lo, gone, w, D):
        lo = max(0, lo - 1)
        assert hi - lo <= 100
    return lo, hi, q, w


def all3(y, h, indices, V=30, A=8, verbose=False):
    n = len(y)
    indices = sorted(indices)
    el, eh, q, w = bound(y, h, indices, V, A)
    if len(indices) <= 3 or eh <= 2:
        return el, eh, el, eh, 0
    B, _ = stencils(np.array(h) / US, V, A)
    # Large dual support entries provide only a search order.
    weight = norm(B.T @ w)
    pick = sorted(indices, key=lambda i: -weight[i])[:3]
    l, u, x, _ = bound(y, h, pick, V, A)
    if eh - l <= 3:
        return el, eh, l, eh, 1
    count = comb(len(indices), 3)
    triples = np.fromiter(
        chain.from_iterable(combinations(indices, 3)), dtype=np.int32, count=count * 3
    ).reshape(-1, 3)
    t = np.array(list(accumulate(h, initial=0))) / US
    i, j, k = triples.T
    left, right = t[j] - t[i], t[k] - t[j]
    priority = (
        norm(y[j] - y[i] - (left / (left + right))[:, None] * (y[k] - y[i]))
        - A / 2 * left * right
    )

    # A solution can certify many triples. A new radius never invalidates an earlier certificate.
    def uncovered(x, triples):
        bad = score(x, y, h, V, A, u, D)
        assert bad is not None
        flag = np.zeros(n, bool)
        flag[list(bad)] = True
        return flag[triples].any(axis=1)

    todo = uncovered(x, triples)
    triples = triples[todo][np.argsort(-priority[todo])]
    calls = 1
    while len(triples):
        pick = triples[0].tolist()
        ll, uu, x, _ = bound(y, h, pick, V, A)
        calls += 1
        l = max(l, ll)
        u = max(u, uu)
        if eh - l <= 3:
            return el, eh, l, eh, calls
        todo = uncovered(x, triples)
        assert not todo[0]
        triples = triples[todo]
        if verbose and calls % 200 == 0:
            print("pending", len(triples), calls, flush=True)
    return el, eh, l, u, calls


def run(root):
    base = root / "space16"
    raw = {p: (s, y, h) for p, s, m, y, h in paths(root) if m}
    # Additional check of F3(0) for the plan(s) that had a weak count gap.
    diff = pd.concat([read(p) for p in base.glob("curves*.csv")])
    cases = []
    for row in diff[diff.simple < diff.f0].itertuples():
        s, y, h = raw[row.path]
        E = witnesses(y, h, row.v, row.a, row.t)
        plan = schedule(len(y), E, 0, "prefix", ends=peaks(len(y), E))[0]
        Z = plan[1][0][2]
        targets = sorted(set(range(len(y))) - set(Z))
        l, u, a, b, calls = all3(y, h, targets, row.v, row.a, True)
        print("weak candidate", s, len(targets), l, u, a, b, calls, flush=True)
        cases.append(
            dict(
                site=s,
                n=len(y),
                threshold_cm=row.t,
                exempt=len(Z),
                triples=comb(len(targets), 3),
                all_lo=l,
                all_hi=u,
                triple_lo=a,
                triple_hi=b,
                calls=calls,
            )
        )
    save(base / "cases.csv", pd.DataFrame(cases))
    sub = base / "triples"
    guard(sub)
    rows = []
    for i, (p, (s, y, h)) in enumerate(sorted(raw.items(), key=lambda z: len(z[1][1]))):
        dst = sub / f"{p}.json"
        if not dst.exists():
            l, u, a, b, calls = all3(y, h, range(len(y)), verbose=True)
            save(
                dst,
                dict(
                    path=p,
                    site=s,
                    n=len(y),
                    all_lo=l,
                    all_hi=u,
                    triple_lo=a,
                    triple_hi=b,
                    calls=calls,
                    triples=comb(len(y), 3),
                ),
            )
        import json

        row = json.loads(dst.read_bytes())
        rows.append(row)
        if i % 10 == 0:
            print(i, len(y), row["calls"], flush=True)
    save(base / "all3.csv", pd.DataFrame(rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
