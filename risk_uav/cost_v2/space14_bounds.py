"""Compute attainable and necessary bounds from published endpoint pairs alone."""

import csv, io
from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / "results/space14"


def rows(path):
    with path.open(encoding="utf8", newline="") as file:
        return list(csv.DictReader(file))


def solve(data, t):
    # p[r] is a bound for spending precisely r cuts so far.
    lo, hi = [0], [0]
    for row in data:
        if int(row["threshold"]) != t or int(row["cuts"]) == 0:
            continue
        c, m, n = (int(row[key]) for key in ["cuts", "min_bad", "paths"])
        assert 0 < c <= 2 * m
        for _ in range(n):
            l, h = [10**6] * (len(lo) + c), [10**6] * (len(lo) + c)
            for k in range(len(lo)):
                for j in range(c + 1):
                    val = m if j == 0 else (c - j + 1) // 2
                    l[k + j] = min(l[k + j], lo[k] + val)
                    # Either retain its best uncut trajectory (extra cuts optional)
                    # or spend all c cuts and use a zero-exceedance partition.
                    h[k + j] = min(h[k + j], hi[k] + (m if j < c else 0))
            lo, hi = l, h
    for i in range(len(lo)):
        assert 0 <= lo[i] <= hi[i]
        if i:
            assert lo[i] <= lo[i - 1] and hi[i] <= hi[i - 1]
        yield (t, i, max(0, (len(lo) - i) // 2), lo[i], hi[i], int(lo[i] == hi[i]))


def render():
    s = io.StringIO()
    writer = csv.writer(s, lineterminator="\n")
    writer.writerow(
        [
            "threshold",
            "budget",
            "global_lower",
            "local_lower",
            "endpoint_upper",
            "closed",
        ]
    )
    data = rows(P / "endpoints.csv")
    for t in [10, 20]:
        writer.writerows(solve(data, t))
    return s.getvalue()


if __name__ == "__main__":
    p = P / "bounds.csv"
    if p.exists():
        assert p.read_text(encoding="utf8") == render()
    else:
        p.write_text(render(), encoding="utf8", newline="")
