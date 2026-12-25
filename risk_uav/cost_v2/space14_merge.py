"""Convolve anonymous path profiles and test linear scalarization with rational slopes."""

import csv, io
from fractions import Fraction
from space14_bounds import P, rows


def compose(profiles, t, field):
    a = [0]
    for p in profiles:
        if int(p["threshold"]) != t:
            continue
        b = list(map(int, p[field].split()))
        for _ in range(int(p["paths"])):
            u = [10**9] * (len(a) + len(b) - 1)
            for i, x in enumerate(a):
                for j, y in enumerate(b):
                    u[i + j] = min(u[i + j], x + y)
            a = u
    return a


def supported(f, i):
    low = max(
        [Fraction(0)] + [Fraction(f[i] - f[j], j - i) for j in range(i + 1, len(f))]
    )
    # Later points require a sufficient price. Earlier ones limit that price.
    return all(low <= Fraction(f[j] - f[i], i - j) for j in range(i))


def render():
    profiles = rows(P / "profiles.csv")
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(["threshold", "budget", "lower", "upper", "efficient", "supported"])
    for t in (10, 20):
        a, b = (compose(profiles, t, z) for z in ("lower", "upper"))
        assert len(a) == len(b) and all(l <= h for l, h in zip(a, b))
        for i in range(len(a)):
            ef = not i or a[i] < a[i - 1]
            w.writerow(
                [
                    t,
                    i,
                    a[i],
                    b[i],
                    int(ef) if a == b else "",
                    int(supported(a, i)) if a == b and ef else "",
                ]
            )
    return s.getvalue()


if __name__ == "__main__":
    p = P / "frontier.csv"
    if p.exists():
        assert p.read_text(encoding="utf8") == render()
    else:
        p.write_text(render(), encoding="utf8", newline="")
