"""Conservative second bounds. No trigonometric functions, no scaled-row builder."""

from space19i_cross import rows, F
from space19l_dev import feed, Path, sys
from space19m_report import opened, save
from math import isqrt

T = 10**36


def bound(h, c):
    l, r = c["S"][0], c["S"][-1]
    n = 1 + r - l
    z = c["Z"]
    d = c["radius"]
    base = isqrt((z[2 * n] - d) * T)
    top = isqrt((z[2 * n] + d) * T) + 1
    # Work in units 1/T^2. Accumulate products as independent intervals.
    ell = [[F(0), F(0)] for _ in range(n)]
    upp = [[F(0), F(0)] for _ in range(n)]
    for j, (a, b, u) in enumerate(rows(n, h[l:r])):
        if not b or j not in c["act"]:
            continue
        center = min(a) + len(a) - 2
        lam = z[2 * n + 1 + c["act"].index(j)]
        for i, m in a.items():
            if center == i or l + i in c["S"]:
                continue
            for p, v in a.items():
                coeff = (center - i) * m * v * u * u
                for k in (0, 1):
                    q = z[2 * p + k]
                    ends = [
                        coeff * (q + a0) * (lam + b0)
                        for a0 in [d, -d]
                        for b0 in [d, -d]
                    ]
                    ell[i][k] += min(ends)
                    upp[i][k] += max(ends)
    force = 0
    for low, high in zip(ell, upp):
        force += isqrt(sum(max(0, p, -q) ** 2 for p, q in zip(low, high)) // 1)

    # Largest entry of each parity chain, lower bounded via sin^2(x)<=x^2.
    def phi(N):
        if N == 2:
            return F(1)
        return F(2, N) * (2 - F(10 if N % 2 == 0 else 5, N * N))

    def fails(c0):
        return force * c0 * (base - T // 1000) >= T * top * (T // 1000)

    return fails(F(2, n - 2)), fails(min(phi(N) for N in range(2, n - 1)))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    root, src, out = map(Path, sys.argv[1:])
    P = {r["path"]: r for r in opened(src)[0]}
    seen = set()
    totals = [0, 0]
    for p, s, y, h, c in feed(root):
        if p not in P:
            continue
        seen.add(p)
        for j, (ok, k) in enumerate(zip(bound(h, c), ["any", "sine"])):
            if ok:
                assert P[p][k]
                totals[j] += 1
    assert len(seen) == len(P) == 568
    save(out / "mass_cross.csv", [dict(count=len(P), any=totals[0], sine=totals[1])])
