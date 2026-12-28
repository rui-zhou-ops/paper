"""Independent checks of key post-lock decisions, using the physical rows."""

from space19m_report import opened, save, Path, sys
from space19l_dev import feed, threadpool_limits
from space19l_cross import kernel, high, Q, isqrt, accumulate
from space18_refine import solve


T = 10**36


def endpoints(y, h, c, a, r, E):
    l = c["S"][0]
    w = c["S"][-1] - l + 1
    z = c["Z"]
    t = list(accumulate((Q(u, 10**6) for u in h[a : a + r - 1]), initial=Q(0)))
    g = [(0, 0)] * r
    for j in c["S"]:
        if a < j < a + r - 1:
            k = c["act"].index(j - l) + 2 * w + 1
            g[j - a] = tuple(
                Q(z[k], T) * (Q(y[j][s]) - Q(y[l][s]) - Q(z[2 * (j - l) + s], T))
                for s in [0, 1]
            )
    v, f = kernel(t, g, 0, r - 1)
    cost = sum(4 * (t[j + 1] - t[j - 1]) * high(p) for j, p in v.items())
    val = (
        sum(
            Q(u) * Q(q)
            for X, Y in zip(f, y[a : a + r], strict=True)
            for u, q in zip(X, Y)
        )
        - cost
    )
    gap = E - val / sum(map(high, f))
    assert isinstance(gap, Q) and 0 <= gap < Q(1, 1000)
    return gap


def direction(h, c):
    # Independent interval reconstruction from unscaled, physical velocity rows.
    from space19i_cross import rows

    n = c["S"][-1] + 1 - c["S"][0]
    h = h[c["S"][0] : c["S"][-1]]
    L = c["act"]
    A = set(i for i in L if i < n)
    z, R = c["Z"], c["radius"]
    v = [[Q(0), Q(0)] for _ in range(n)]
    err = [Q(0)] * n
    touched = set()
    for j, (terms, cap, scale) in enumerate(rows(n, h)):
        if j not in L or j < n:
            continue
        mid = min(terms) + len(terms) - 2
        lam = z[2 * n + 1 + L.index(j)]
        for i, u in terms.items():
            if mid == i or i in A:
                continue
            touched.add(i)
            for k in range(2):
                for q, d in terms.items():
                    fact = (mid - i) * u * d * scale**2
                    v[i][k] += fact * lam * z[2 * q + k]
                    if k == 0:
                        err[i] += (
                            abs(fact)
                            * R
                            * (abs(lam) + max(abs(z[2 * q]), abs(z[2 * q + 1])) + R)
                        )
    if not touched:
        return "finite"
    return (
        "infinite" if any(max(map(abs, v[i])) > err[i] for i in touched) else "unknown"
    )


def audit(root, src, out):
    X, _ = opened(src)
    flags = []
    for (p, s, y, h, c), x in zip(feed(root), X, strict=True):
        assert x["path"] == p and s == x["site"]
        if not c["S"]:
            continue
        w = x["w"]
        L = x["left"]
        z = c["Z"][2 * w]
        lo = Q(isqrt((z - c["radius"]) * T), T)
        hi = Q(isqrt((z + c["radius"]) * T) + 1, T)
        flag = direction(h, c)
        rec = {"site": s, "status": flag}
        for m in ["Xin", "Xout"]:
            a, r = x[m]["A"], x[m]["W"]
            if 0 < r < w:
                rec[m] = endpoints(y, h, c, a, r, hi)
        stats = {
            "witness": 0,
            "excluded": 0,
            "unresolved": 0,
            "disjoint": 0,
            "overlap": 0,
            "cases": 0,
            "remote_only": 0,
        }
        seen = set()

        def verify(i, j, good):
            if (i, j) in seen:
                return
            seen.add((i, j))
            a, b = solve(y[i:j], h[i : j - 1], ())
            assert a <= b and not (
                hi - Q(a, 10**9) < Q(1, 1000) and lo - Q(b, 10**9) >= Q(1, 1000)
            )
            if hi - Q(a, 10**9) < Q(1, 1000):
                assert good
                stats["witness"] += 1
            elif lo - Q(b, 10**9) >= Q(1, 1000):
                assert not good
                stats["excluded"] += 1
            else:
                stats["unresolved"] += 1

        if x["B1"]["W"] == 0:
            assert hi < Q(1, 1000)
        else:
            for m in ("B0", "B1", "B2", "Inside"):
                a, r = x[m]["A"], x[m]["W"]
                if r < w:
                    verify(a, a + r, True)
            v = x["Inside"]["W"]
            r = x["B1"]["W"]
            if v > r:
                stats["cases"] = 1
                for i in range(L, L + w - v + 2):
                    verify(i, i + v - 1, False)
                # Is even one overlap possible with the original hull?
                anyhit = False
                unknown = False
                for i in range(max(0, L - r + 1), min(len(y) - r + 1, L + w)):
                    a, b = solve(y[i : i + r], h[i : i + r - 1], ())
                    assert a <= b
                    if hi - Q(a, 10**9) < Q(1, 1000):
                        anyhit = True
                        break
                    if lo - Q(b, 10**9) < Q(1, 1000):
                        unknown = True
                if anyhit:
                    stats["overlap"] = 1
                elif not unknown:
                    stats["remote_only"] = 1
                else:
                    stats["unresolved"] += 1
                if x["B1"]["A"] >= L + w or x["B1"]["A"] + r <= L:
                    stats["disjoint"] = 1
        rec.update(stats)
        flags.append(rec)
    summary = []
    for s in ("all", "08", "09", "10", "13"):
        rows = [x for x in flags if s == "all" or x["site"] == s]
        d = dict(group=s, positive=len(rows))
        d.update(
            {
                k: sum(x["status"] == k for x in rows)
                for k in ("finite", "infinite", "unknown")
            }
        )
        d.update({k: sum(x[k] for x in rows) for k in stats})
        for m in ("Xin", "Xout"):
            vals = [x[m] for x in rows if m in x]
            d[m] = len(vals)
            d[m + "_max_loss_nm_ceiling"] = max(
                [-(-a * 10**9 // 1) for a in vals], default=0
            )
        summary.append(d)
    save(out / "audit.csv", summary)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with threadpool_limits(limits=1):
        audit(*map(Path, sys.argv[1:]))
