"""Split subset families by required/removed observations. No reliance on a candidate list."""

from space16_triples import *


def split3(y, h, order=3):
    n = len(y)
    allp = tuple(range(n))
    el, eh, q, w = bound(y, h, allp)
    if n <= order or eh <= 2:
        return el, eh, el, eh, 0
    B, _ = stencils(np.array(h) / US, 30, 8)
    lower = upper = calls = 0
    stack = [((), allp, eh, w)]
    while stack:
        req, free, hi, w = stack.pop()
        keep = req + free
        if hi is None:
            if len(req) == order:
                keep = req
            l, hi, _, w = bound(y, h, keep)
            calls += 1
            if len(keep) <= order:
                lower = max(lower, l)
        if len(keep) <= order or hi <= lower + 3:
            upper = max(upper, hi)
            continue
        weight = norm(B.T @ w)
        i = max(free, key=lambda a: weight[a])
        tail = tuple(z for z in free if z != i)
        if len(keep) > order:
            stack.append((req, tail, None, None))
        stack.append((req + (i,), tail, None if len(req) == order - 1 else hi, w))
        if calls > 2000:
            # The remaining subproblems inherit the root upper bound.
            return el, eh, lower, eh, calls
    return el, eh, lower, upper, calls


def run(root):
    base = root / "space16"
    out = base / "tree"
    guard(out)
    import json

    rows = []
    for p, s, m, y, h in sorted(paths(root), key=lambda z: (-z[2], len(z[3]))):
        path = out / f"{p}.json"
        if not path.exists():
            l, u, a, b, calls = split3(y, h)
            save(
                path,
                dict(
                    path=p,
                    site=s,
                    mixed=m,
                    n=len(y),
                    all_lo=l,
                    all_hi=u,
                    triple_lo=a,
                    triple_hi=b,
                    calls=calls,
                    triples=comb(len(y), 3),
                ),
            )
        row = json.loads(path.read_bytes())
        rows.append(row)
        if len(rows) % 100 == 0:
            print(
                len(rows),
                sum(z["calls"] for z in rows),
                max(z["calls"] for z in rows),
                flush=True,
            )
    save(base / "tree.csv", pd.DataFrame(rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
