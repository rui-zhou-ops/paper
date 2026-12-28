"""Post-hoc. Necessary conditions for the sum of scores. Seal before stratifying."""

from space19l_core import F, T, sine2, row, isqrt, ETA
from functools import lru_cache


@lru_cache(None)
def parity(k):
    def peak(p):
        return max([sine2(j, k + 1)[0] for j in range(p, k + 1, 2)], default=F(0))

    return F(2, k + 1) * (peak(1) + peak(2))


def mass(h, c):
    S = c["S"]
    w = S[-1] - S[0] + 1
    local = h[S[0] : S[-1]]
    Z = c["Z"]
    R = c["radius"]
    e0 = F(isqrt((Z[2 * w] - R) * T), T)
    e1 = F(isqrt((Z[2 * w] + R) * T) + 1, T)
    assert e1 >= e0 >= ETA
    x = [(0, 0)] * w
    v = [[F(0), F(0)] for _ in x]
    error = [F(0)] * w
    for j, l in enumerate(c["act"], 2 * w + 1):
        if l < w:
            continue
        u, _, _ = row(x, local, l)
        d = u[-2][0]
        bound = sum(abs(a) for _, a in u) * R
        b = [sum(a * Z[2 * i + q] for i, a in u) for q in (0, 1)]
        for i, a in u:
            if d == i or i + S[0] in S:
                continue
            for q in (0, 1):
                v[i][q] += (d - i) * a * b[q] * Z[j] / T**2
            error[i] += abs(a) * (Z[j] * bound + R * (max(map(abs, b)) + bound)) / T**2
    total = F(0)
    for a, e in zip(v, error):
        q = sum(max(0, abs(t) - e) ** 2 for t in a)
        # D uses the normalized (not squared) motion vector.
        total += F(isqrt((q * T * T) // 1), T) / e1
    p = min(parity(k) for k in range(1, w - 2))
    u = F(2, w - 2)
    assert p >= u

    def impossible(factor):
        return (e0 - ETA) * factor * total >= ETA

    return {"nonzero": total > 0, "any": impossible(u), "sine": impossible(p)}


if __name__ == "__main__":
    from space19l_dev import feed, Path, json, sha256, sys

    if not __debug__:
        raise RuntimeError("Assertions required")
    root, dest = map(Path, sys.argv[1:])
    assert dest.resolve().is_relative_to((root / "space19m/private").resolve())
    dest.mkdir(parents=True, exist_ok=False)
    out = []
    for p, s, y, h, c in feed(root):
        if c["S"] and c["S"][-1] - c["S"][0] >= 3:
            out.append(dict(path=p, site=s, **mass(h, c)))
    assert len(out) == 568
    b = json.dumps(out, separators=(",", ":")).encode()
    (dest / "private.json").write_bytes(b)
    digest = sha256(b).hexdigest()
    (dest / "lock.json").write_text(json.dumps(dict(sha256=digest)))
    print(digest)
