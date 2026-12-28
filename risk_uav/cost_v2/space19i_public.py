"""Stand-alone audit of public examples, formulas and totals. Python >=3.10, no packages."""

from pathlib import Path
import csv, json, sys
from fractions import Fraction as F
from itertools import product
from statistics import median
from space19i_verify import check
from space19i_cross import audit
from space19i_stability import testcases


def tables(folder):
    def rows(name):
        with (folder / (name + ".csv")).open(encoding="utf8") as f:
            return list(csv.DictReader(f))

    allrows = rows("transition")
    sample = {a["group"]: a for a in rows("sample")}
    quality = rows("quality")
    timing = rows("timing")
    groups = rows("exact")
    stability = rows("stability")
    assert len(groups) == 15 and len(timing) == len(quality) == 70
    for g in groups:
        name = g["group"]
        v = [
            (int(x["exact"]), int(x["approx"]), int(x["count"]))
            for x in allrows
            if x["group"] == name
        ]
        n = int(g["n"])
        assert n == sum(z for i, j, z in v)
        assert all(i >= j for i, j, z in v)
        assert int(g["total"]) == sum(i * z for i, j, z in v)
        assert int(g["approx"]) == sum(j * z for i, j, z in v)
        assert int(g["extra"]) == sum(z for i, j, z in v if i > j)
        assert int(g["unknown"]) == 0
        if name == "open29":
            assert n == 29 and int(g["total"]) == 127
            continue
        if name in sample:
            assert int(sample[name]["total"]) == int(g["total"])
            assert int(sample[name]["over3"]) == sum(z for i, j, z in v if i > 3)
        x = [r for r in quality if r["group"] == name and r["method"] != "G4"]
        assert len(x) == 4
        for r in x:
            assert int(r["size"]) == int(g["approx"])
            assert all(int(r[k]) == n for k in ["complete", "same", "both"])
            assert int(r["W"]) == int(r["span"])
            assert float(r["high_nm_max"]) < 1e6 and float(r["cert_nm_max"]) < 1e6
        t = {r["method"]: r for r in timing if r["group"] == name}
        for m, r in t.items():
            assert median([float(r["s" + str(i)]) for i in range(1, 4)]) == float(
                r["median_s"]
            )
            if m != "G4":
                assert sum(
                    float(r["s" + str(i)]) < float(t["I0"]["s" + str(i)])
                    for i in range(1, 4)
                ) == int(r["rounds_faster"])
    assert sum(int(sample[k]["positions"]) for k in ["08", "09", "10", "13"]) == 58946
    for r in stability:
        n = int(r["n"])
        v = [int(r[f"e_{j}"]) for j in range(3, 13)]
        assert v == sorted(v) and n == v[-1] + int(r["unresolved"])
    for r in rows("synthetic"):
        n, k = int(r["n"]), int(r["r"])
        if r["family"] == "scalar":
            for name, b in [("P", max(0, k - 2)), ("Q", max(0, (k - 1) // 2))]:
                u = min((n - 1) // 2, b)
                assert (
                    int(r[name + "_lo_nm"]) - 1
                    <= F(u * 10**7, u + 1)
                    <= int(r[name + "_hi_nm"]) + 1
                )
        elif r["family"] == "rotation" and 1 <= k < n:
            assert F(10**7, 160 * k * k) <= 10**7 - int(r["P_hi_nm"]) + 1
    return len(groups)


def algebra():
    # Work in units of tenths of a millimetre.
    x = [0, 29800, 58800, 88550, 118548]
    y = [-20, 29820, 58780, 88532, 118566]
    step = [q - p for p, q in zip(x, x[1:])]
    assert max(step) < 30000 and [q - p for p, q in zip(step, step[1:])] == [
        -800,
        750,
        248,
    ]
    assert [q - p for p, q in zip(x, y)] == [-20, 20, -20, -18, 18]
    assert y[0] - 2 * y[1] + y[2] == -880 and y[4] - y[3] - 30000 == 34
    assert all(abs(y[i] - y[j]) < 30000 * (j - i) for j in range(3) for i in range(j))
    count = 0
    u = [(1, 0), (0, 1), (-1, 0), (0, -1)] * 5
    for n in range(4, 14):
        for mask in product([0, 1], repeat=n):
            s = sum(mask)
            if s == 0 or s == n:
                continue
            r = [1 if k else -int(0 < i < n - 1) for i, k in enumerate(mask)]
            r[mask.index(0)] -= n - 2 + sum(r)
            c = [r[0], 0]
            for j in range(1, n - 2):
                c.append(c[j - 1] + r[j] + 1)
            c.append(-r[-1])
            a = (
                [0]
                + [
                    (int(j == 1) - int(j == n - 2)) * c[j] - r[j]
                    for j in range(1, n - 1)
                ]
                + [0]
            )
            z = [
                [a[i] * u[i][l] + 2 * c[i] * u[i + 1][l] for l in range(2)]
                for i in range(n)
            ]
            b = [(0, 0), *u[1 : n - 1], (0, 0)]
            for i, p in enumerate(z):
                assert sum(v * v for v in p) <= 64 * s * s
                assert (
                    sum(
                        (b[i - 1][l] - 2 * b[i][l] + b[(i + 1) % n][l]) * p[l]
                        for l in (0, 1)
                    )
                    == 2 * r[i]
                )
                if 0 < i < n - 1:
                    assert (
                        sum(
                            u[i][l] * (z[i - 1][l] - 2 * p[l] + z[i + 1][l])
                            for l in (0, 1)
                        )
                        == -2
                    )
            count += 1
    return count


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    root = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).parent / "results/space19i"
    )
    f = root / "examples.json"
    a = json.loads(f.read_bytes())
    assert len(a) == 8
    for r in a:
        assert (
            audit(r["y"], r["h"], r["cert"])
            == check(r["y"], r["h"], r["cert"])
            == r["size"]
        )
    testcases(f)
    print(
        "OK",
        len(a),
        "synthetic certificates,",
        tables(root),
        "groups,",
        algebra(),
        "proper subsets",
    )
