"""Finite common-weight scores. Integer enclosures, no solver or disk I/O."""

from fractions import Fraction as F
from math import isqrt
from space19i_cross import rows
from space19n_math import coeff

T = 10**36
SCALE = 10**30
ETA = SCALE // 1000
UNIT = 10**15


def ceilq(x):
    return -(-x // 1)


def dot(x, y):
    return x[0] * y[0] + x[1] * y[1]


def length(x):
    return isqrt(dot(x, x))


def blocks(h, c):
    """C[i][r] contains the centered, E-scaled contributions for r=-1,0,1.
    The last coordinate bounds their Euclidean error in the same units."""
    l, r = c["S"][0], c["S"][-1]
    n = r - l + 1
    Z = c["Z"]
    rad = c["radius"]
    el = isqrt((Z[2 * n] - rad) * SCALE**2 // T)
    eh = isqrt((Z[2 * n] + rad) * SCALE**2 // T) + 1
    assert n >= 4 and eh >= el > 0
    A = [[[0, 0, 0] for _ in range(3)] for _ in range(n)]
    for j, (row, limit, scale) in enumerate(rows(n, h[l:r])):
        if not limit or j not in c["act"]:
            continue
        center = min(row) + len(row) - 2
        lam = Z[2 * n + 1 + c["act"].index(j)]
        for axis in (0, 1):
            coord = sum(v * Z[2 * i + axis] for i, v in row.items())
            err = rad * sum(abs(v) for v in row.values())
            for i, v in row.items():
                mult = v * scale**2 * SCALE / T**2
                mid = coord * lam * mult
                deviation = (err * abs(lam) + rad * (abs(coord) + err)) * abs(mult)
                u = A[i][center - i + 1]
                u[axis] += mid // 1
                u[2] += ceilq(deviation) + 1
    zero = set(range(n)) - {j - l for j in c["S"]}
    return A, zero, el, eh


def local_scores(A, zero, el, eh):
    k = len(A) - 3
    sharp = coeff(k)
    z = positive = tilted = 0
    flo = fhi = 0
    # Each trial uses t=1+lambda/k and its reciprocal.
    ratios = [(2 * k + j, 2 * k) for j in (1, 2, 4, 8, 16, 32, 64)]
    for i, (L, C, U) in enumerate(A):
        g = tuple(L[j] + C[j] + U[j] for j in (0, 1))
        er = L[2] + C[2] + U[2]
        lo = max(0, length(g) - er)
        hi = length(g) + 1 + er
        d = tuple(U[j] - L[j] for j in (0, 1))
        dl = max(0, length(d) - L[2] - U[2])
        dh = length(d) + 1 + L[2] + U[2]
        if i in zero:
            assert not lo
            z += dl
            continue
        # F minus forced-zero part, in units of SCALE after dividing by E.
        flo += dl**2 // (dl + k * hi)
        fhi += ceilq(F(dh**2, dh + k * lo))
        p = max(0, (sharp * dl) // 1 - 2 * hi)
        positive += p
        best = p
        if lo:
            for u, v in ratios:
                for l, r in [(u * u, v * v), (v * v, u * u)]:
                    x = tuple(l * L[j] + u * v * C[j] + r * U[j] for j in (0, 1))
                    e = l * L[2] + u * v * C[2] + r * U[2]
                    prod = dot(g, x) + er * (length(x) + 1) + hi * e
                    denom = lo if prod >= 0 else hi
                    gap = length(x) - e - ceilq(F(prod, denom))
                    if gap > 0:
                        best = max(best, gap * v**k // (u**k * u * v))
        tilted += best
    assert 0 <= flo <= fhi

    def fails(delta):
        return el >= ETA and (el - ETA) * delta >= eh * ETA

    return dict(
        old=fails(F(2 * z, k + 1)),
        sharp=fails(sharp * z),
        positive=fails(sharp * z + positive),
        tilt=fails(sharp * z + tilted),
        f_lo=flo * UNIT // eh,
        f_hi=ceilq(F(fhi * UNIT, el)),
    )


def mapping(A, k):
    # theta[j] is located at s=j+1; contribution from a right center moves left.
    for row in A:
        for s in range(k + 2):
            yield [
                (s + r - 2, v)
                for r, v in enumerate(row)
                if 0 <= s + r - 2 < k and any(v)
            ]


def upper(A, weights):
    """Outward rounded upper bound on sum of norms times E, units SCALE."""
    den = sum(weights)
    assert den > 0 and min(weights) >= 0
    total = 0
    for terms in mapping(A, len(weights)):
        x, y, e = (sum(weights[j] * v[a] for j, v in terms) for a in (0, 1, 2))
        total += length((x, y)) + 1 + e
    return (total + den - 1) // den


def lower(A, k, directions):
    """Exact linear minimization over the probability simplex, after rounding."""
    vals = [0] * k
    for terms, p in zip(mapping(A, k), directions, strict=True):
        assert dot(p, p) <= UNIT**2
        for j, v in terms:
            vals[j] += dot(p, v) - UNIT * v[2]
    return min(vals) // UNIT


def classify(lo, hi, el, eh):
    assert lo <= hi
    if (eh - ETA) * hi < el * el:
        return "accept"
    if (el - ETA) * lo >= eh * eh:
        return "exclude"
    return "open"
