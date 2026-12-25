"""A posteriori six-observation radius gaps, including the small-radius regime."""

from space18_transfer import (
    classify,
    paths,
    guard,
    save,
    pd,
    Path,
    sys,
    np,
    threadpool_limits,
)
from space18_speed import Template, score, separate, cone, US, V, A
from math import ceil, floor
from collections import Counter
import time


def bracket(y, h, Z, q, v, w):
    U = (
        ceil(
            np.linalg.norm(q - y, axis=1)[[i for i in range(6) if i not in Z]].max()
            * US
        )
        + 1
    )
    bad = score(q, y, h, V, A, U, US)
    if bad is None or not set(bad).issubset(Z):
        return None
    for margin in (1, 3, 10, 30, 100):
        L = max(0, floor(v * US) - margin)
        if L == 0 or separate(y, h, V, A, L, Z, w, US):
            assert L <= U
            return L, U
    return None


def solve(y, h, Z):
    for slack in (1e-8, 1e-7, 1e-6):
        q, l, u, _, w = cone(y, h, V, A, Z, slack)
        ans = bracket(y, h, Z, q, u, w)
        if ans and ans[1] - ans[0] < 40:
            return ans
    raise ArithmeticError(("missing certified bracket", Z, ans))


def each(model, y, h):
    q, v, w = model.solve(y, h)
    out = bracket(y, h, (), q, v, w)
    if not out or out[1] - out[0] >= 40:
        out = solve(y, h, ())
    L, U = out
    # Try eliminating a position with small dual mass. Rebuild and recheck the exact functional.
    if U < 10:
        return L, U, 0, U, 0
    g = np.zeros_like(y)
    g[:5] -= w[:5]
    g[1:] += w[:5]
    a = np.asarray(h, dtype=float)
    g[:-2] += w[5:] * (a[1:] / (a[:-1] + a[1:]))[:, None]
    g[1:-1] -= w[5:]
    g[2:] += w[5:] * (a[:-1] / (a[:-1] + a[1:]))[:, None]
    order = list(map(int, np.argsort(np.linalg.norm(g, axis=1), kind="stable")))
    for k in order:
        if separate(y, h, V, A, U - 10, (k,), w, US):
            return L, U, U - 10, U, 0
    lo = 0
    hi = 0
    for j, k in enumerate(order, 1):
        l, u = solve(y, h, (k,))
        lo = max(lo, l)
        hi = max(hi, u)
        if U - lo <= 10:
            return L, U, lo, U, j
    return L, U, lo, min(U, hi), 6


def aggregate(raw):
    a = []
    for site in ("08", "09", "10", "13", "all"):
        z = raw if site == "all" else raw[raw.site == site]
        for cat in ("covered", "excluded", "all"):
            g = z if cat == "all" else z[z["group"] == cat]
            assert len(g) > 0
            r = dict(
                site=site,
                group=cat,
                windows=len(g),
                extra=int(g.extra.sum()),
                over5=int((g.L >= 5 * US).sum()),
                max_low=int(g.low.max()),
                max_high=int(g.high.max()),
                under10um=int((g.high <= 10).sum()),
            )
            for t in [1000, 10000, 100000]:
                r[f"pass{t}"] = int((g.high < t).sum())
                r[f"fail{t}"] = int((g.low > t).sum())
                r[f"open{t}"] = len(g) - r[f"pass{t}"] - r[f"fail{t}"]
            a.append(r)
    return pd.DataFrame(a)


def run(root, dest):
    guard(dest)
    tic = time.perf_counter()
    rows = []
    model = Template(6)
    with threadpool_limits(limits=1):
        for p, s, _, y, h in paths(root):
            for i in range(len(y) - 5):
                H = h[i : i + 5]
                tag = classify(tuple(H))
                assert tag != "open"
                group = "excluded" if tag == "excluded" else "covered"
                L, U, l, u, k = each(model, y[i : i + 6], H)
                assert 0 <= l <= u <= U and L <= U
                low = max(0, L - u)
                high = U - l
                rows.append(
                    dict(
                        site=s,
                        group=group,
                        L=L,
                        U=U,
                        l5=l,
                        u5=u,
                        low=low,
                        high=high,
                        extra=k,
                    )
                )
                if len(rows) % 10000 == 0:
                    print(len(rows), time.perf_counter() - tic, flush=True)
    raw = pd.DataFrame(rows)
    assert len(raw) == 53732 and (raw.group == "excluded").sum() == 2257
    save(dest / "private_six.csv", raw)
    z = aggregate(raw)
    save(dest / "actual.csv", z)
    print(z.to_string(index=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
