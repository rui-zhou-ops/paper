"""Retrospective diagnostic. The zero test encloses the whole multiplier box."""

from space19l_core import F, T, prepare, ETA, sine2, length, isqrt


def test(h, c, case):
    E, Y, a, m, rows = case
    n = len(Y)
    z = c["Z"]
    R = c["radius"]
    e0 = isqrt((z[2 * n] - R) * T)
    odd = [[F(0), F(0)] for i in Y]
    err = [F(0) for i in Y]
    for j, (d, coeff, u, cost) in enumerate(rows, 2 * n + 1 + len(c["S"])):
        # |lambda X - lambda0 X0| <= |lambda0| deltaX + delta*(|X0|+deltaX)
        L = sum(abs(v) for i, v in coeff)
        B = max(abs(sum(v * z[2 * i + k] for i, v in coeff)) for k in [0, 1])
        delta = R * (z[j] * L + B + L * R) / T**2
        for i, v in coeff:
            if i == d:
                continue
            for k in range(2):
                odd[i][k] += v * (d - i) * u[k]
            err[i] += delta * abs(v)
    if any(not a[i] and max(map(abs, v)) > err[i] for i, v in enumerate(odd)):
        return "infinite", None
    if any(not a[i] and m[i] for i in range(n)):
        return "unknown", None
    if n < 4:
        return "finite", None
    D = F(0)
    for i, v in enumerate(odd):
        if a[i]:
            b = length([abs(x) + err[i] for x in v]) * T / e0
            D += min(m[i], b) ** 2 / a[i]
    _, s = sine2(1, n - 2)
    Z = 2 * s * (D + sum(m))
    return "finite", E * Z / (1 + Z) / ETA


def run(root, out):
    from space19l_dev import feed
    from space19l_report import save
    from statistics import median

    allrows = []
    for p, site, y, h, c in feed(root):
        if c["S"]:
            case = prepare(y, h, c)
            flag, v = test(h, c, case)
            allrows.append((site, flag, v))
    records = []
    for s in ["all", "08", "09", "10", "13"]:
        R = [x for x in allrows if s == "all" or x[0] == s]
        v = [z for _, _, z in R if z is not None]
        records.append(
            dict(
                group=s,
                positive=len(R),
                finite=sum(x[1] == "finite" for x in R),
                infinite=sum(x[1] == "infinite" for x in R),
                unknown=sum(x[1] == "unknown" for x in R),
                tested=len(v),
                pass_count=sum(x < 1 for x in v),
                minimum_mm=float(min(v)),
                median_mm=float(median(v)),
            )
        )
    save(out / "odd.csv", records)


if __name__ == "__main__":
    from pathlib import Path
    import sys

    if not __debug__:
        raise ValueError("Enable assertions")
    run(*map(Path, sys.argv[1:]))
