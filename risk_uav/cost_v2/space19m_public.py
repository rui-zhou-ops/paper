"""Portable public audit. No private observations and no packages required."""

from pathlib import Path
import csv, sys, subprocess
from statistics import median
from itertools import product
from math import sin, cos, pi
from fractions import Fraction as Q


def moment():
    from space19m_mass import parity

    count = 0
    for k in range(1, 7):
        for w in product([0, 1, 2], repeat=k):
            if not sum(w):
                continue
            t = [0, 0] + list(w) + [0, 0]
            for l, u in product([-3, 0, 1, 2], repeat=2):
                f = [l * (a - b) + u * (c - b) for a, b, c in zip(t, t[1:], t[2:])]
                assert sum(f) == 0 and sum(i * q for i, q in enumerate(f)) == sum(w) * (
                    l - u
                )
                assert (k + 1) * sum(map(abs, f)) >= 2 * sum(w) * abs(l - u)
                if w == w[::-1]:
                    assert 2 * sum(map(abs, f)) >= abs(l - u) * sum(
                        abs(x - y) for x, y in zip(t, t[2:])
                    )
                count += 1
    print("exact first-moment tests", count)
    for k in range(1, 101):
        t = (
            [0, 0]
            + [2 * sin(i * pi / (k + 1)) ** 2 / (k + 1) for i in range(1, k + 1)]
            + [0, 0]
        )
        b = sum(abs(a - c) for a, c in zip(t, t[2:])) / 2
        assert abs(b - float(parity(k))) < 1e-12 and b >= 2 / (k + 1) - 1e-14
        for l, u in product([-2, 0, 3], repeat=2):
            v = sum(abs(l * (a - z) + u * (c - z)) for a, z, c in zip(t, t[1:], t[2:]))
            assert (
                -1e-12
                <= v - b * abs(l - u)
                <= 2 * sin(pi / (k + 1)) ** 2 * (abs(l) + abs(u)) + 1e-12
            )
    print("100 numerical parity coefficients and 900 cancellation checks")


def main():
    root = Path(__file__).resolve().parent
    for name in [
        "space19l_public",
        "space19m_test",
        "space19m_filter",
        "space19m_dual",
    ]:
        subprocess.run(
            [sys.executable, "-B", "-S", str(root / (name + ".py"))], check=True
        )
    moment()

    def table(name):
        with (root / "results" / ("space19" + name + ".csv")).open(
            encoding="utf8"
        ) as f:
            return list(csv.DictReader(f))

    for fname in ["width", "calls", "time", "post", "mass", "audit"]:
        rows = table("m/" + fname)
        for r in rows:
            if r.get("median_ns"):
                assert int(r["median_ns"]) == median(
                    int(r["ns" + str(i)]) for i in [1, 2, 3]
                )
            if r["group"] == ("eligible" if fname == "mass" else "all"):
                for k, v in r.items():
                    if k in (
                        "method",
                        "group",
                        "condition",
                        "median_ns",
                        "worst_segment_median_ns",
                    ) or k.endswith("ceiling"):
                        continue
                    assert int(v) == sum(
                        int(t[k])
                        for t in rows
                        if t["group"] in ("08", "09", "10", "13")
                        and t.get("method") == r.get("method")
                        and t.get("condition") == r.get("condition")
                    ), (k, v)
            if fname == "width":
                assert int(r["optimal"]) <= int(r["total"]) <= int(r["original"])
                assert int(r["at_min"]) <= int(r["shorter"]) <= int(r["opportunity"])
                if r["method"] in ("B0", "B1", "B2"):
                    assert r["optimal"] == r["total"]
            if fname in ("calls", "post") and r["method"] not in ("Xin", "Xout"):
                assert not int(r["unknown"]) and int(r["checked"]) == sum(
                    int(r.get(k, 0))
                    for k in ["path", "shift", "barrier", "analytic", "cones"]
                )
            if fname == "audit":
                assert int(r["positive"]) == int(r["finite"]) + int(r["infinite"])
                assert not int(r["unresolved"]) and int(r["cases"]) == int(
                    r["overlap"]
                ) + int(r["remote_only"])
            if fname == "mass":
                assert (
                    int(r["any"])
                    <= int(r["sine"])
                    <= int(r["nonzero"])
                    <= int(r["count"])
                )
    win = {(r["group"], r["method"]): r for r in table("m/width")}
    for r in table("l/extra"):
        if r["group"] in ("all", "eligible", "hard"):
            new = win[r["group"], {"X": "Xin", "combo": "mixin"}[r["method"]]]
            assert all(new[k] == r[k] for k in ["shorter", "at_min", "total"])
    for r in table("m/post"):
        assert (
            r["W"] == win[r["group"], "B1"]["optimal"]
            and r["full"] == win[r["group"], "B1"]["count"]
        )
    for r in table("m/calls"):
        if r["method"] in ["Inside", "B0", "B1", "B2"]:
            assert r["full"] == win[r["group"], "B1"]["count"]
    cross = table("m/mass_cross")[0]
    assert all(cross[k] == table("m/mass")[0][k] for k in ("count", "any", "sine"))
    print("19M public checks passed")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    main()
