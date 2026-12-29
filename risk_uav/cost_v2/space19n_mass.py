"""Physical-row enclosures adapted from 19M. No trigonometric functions, no scaled-row builder."""

from space19i_cross import rows, F
from space19l_dev import feed, Path, sys
from space19n_math import coeff as sharp_bound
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

    k = n - 3

    def fails(c0):
        return force * c0 * (base - T // 1000) >= T * top * (T // 1000)

    # All shorter widths admit padding by zero weights, or use the elementary moment bound there.
    vals = [F(2, k + 1), sharp_bound(k), F(1, (k + 1) // 2)]
    assert vals == sorted(vals) and vals[-1] <= F(2, k)
    return dict(
        even=int(k % 2 == 0),
        old=fails(vals[0]),
        sharp=fails(vals[1]),
        symmetric=fails(vals[2]),
    )


if __name__ == "__main__":
    from space19l_dev import json, sha256

    if not __debug__:
        raise RuntimeError("Assertions required")
    root, dest = map(Path, sys.argv[1:])
    assert dest.resolve().is_relative_to((root / "space19n/private").resolve())
    dest.mkdir(parents=True, exist_ok=False)
    out = [
        dict(path=p, site=s, **bound(h, c))
        for p, s, y, h, c in feed(root)
        if c["S"] and c["S"][-1] - c["S"][0] >= 3
    ]
    assert len(out) == 568
    b = json.dumps(out, separators=(",", ":")).encode()
    (dest / "private.json").write_bytes(b)
    (dest / "lock.json").write_text(json.dumps(dict(sha256=sha256(b).hexdigest())))
    print(sha256(b).hexdigest())
