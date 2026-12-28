"""Offline calculations for the revised article. Python 3.10+, standard library.

Uses only released summaries. It cannot validate any individual road input.
All computations below use integer or rational arithmetic. A printed mean
has a conservative rounding allowance, and a maximum is an integer in nm.
"""

from collections import Counter
import csv
from fractions import Fraction as F
from math import isqrt, ceil
from pathlib import Path

if not __debug__:
    raise SystemExit("Enable assertions to run this check.")
src = Path(__file__).resolve().parent / "results" / "space19i"


def rows(table):
    with (src / (table + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def groups(table, method=None):
    entries = [r for r in rows(table) if method is None or r["method"] == method]
    out = {r["group"]: r for r in entries}
    assert len(out) == len(entries)
    return out


def transition(*groups):
    out = Counter()
    for r in rows("transition"):
        if r["group"] in groups:
            out[int(r["exact"]), int(r["approx"])] += int(r["count"])
    return out


def check_examples():
    # Every pair of the three observations has a zero-error constant-velocity fit.
    h, V, A = F(1, 10), 30, 8
    y = (0, 1, 0)
    assert all(abs(y[j] - y[i]) <= V * h * (j - i) for j in range(3) for i in range(j))
    e = (abs(y[0] - 2 * y[1] + y[2]) - A * h * h) / 4
    x = (e, 1 - e, e)
    assert e == F(48, 100) and abs(x[0] - 2 * x[1] + x[2]) == A * h * h
    assert abs(x[1] - x[0]) == abs(x[2] - x[1]) <= V * h
    # Four positions, unit speed and spacing. A constant unit velocity is feasible.
    for a in (F(0), F(1, 10), F(1, 2), F(999, 1000)):
        for q in ((1 - a) / 4, (1 - a) / 2, (1 - a) * F(9, 10)):
            losses = []
            for t in [F(0), q]:
                y = (-t, 3 + t, 2 + a + t, 5 - a - t)
                radius = max(abs(z - (i + 1)) for i, z in enumerate(y))
                assert radius == (y[1] - y[0] - 1) / 2 == 1 + t
                pair = (y[3] - y[2] - 1) / 2
                assert pair == 1 - a - t > 0
                losses.append(radius - pair)
            assert losses == [a, a + 2 * q]
            eta = a + 2 * q
            assert losses[0] < eta and not losses[1] < eta
    print("PASS three-point fit and twelve four-point equality checks")


sites = ("08", "09", "10", "13")
classes = ("equal", "near", "fixed", "pack")
data = groups("quality", "I2")
# In nanometres tau = 1,000,000 - sqrt(8 * 100,000^2).
# The square root is irrational. The least integer b not strictly below tau is
# ceil(tau), *not* floor(tau). Also check the conservative real-valued bound.
eta, eps = 10**6, 10**5
radicand = 8 * eps * eps
cutoff = eta - isqrt(radicand)
assert cutoff == 717158
assert (eta - cutoff) ** 2 < radicand < (eta - cutoff + 1) ** 2


def floor_ratio(total):
    """floor(total / tau), checked by exact squaring of nonnegative integers."""

    def within(k):
        # k*(eta - sqrt(radicand)) <= total.
        d = k * eta - total
        return d <= 0 or d * d <= k * k * radicand

    k = total // cutoff
    while within(k + 1):
        k += 1
    assert within(k) and not within(k + 1)
    return k


def bound(g, reserve):
    r = data[g]
    n = int(r["n"])
    assert n == sum(transition(g).values()) == int(r["complete"]) == int(r["both"])
    m = int(r["high_nm_max"])
    mean = F(r["high_nm_mean"])
    assert 0 <= mean <= m < eta
    # 12 significant digits. For means < 10^6 nm a 0.001 nm
    # allowance dominates decimal and floating-point rounding.
    cap = 1000 * ceil((mean + F(1, 1000)) * n / 1000)
    assert m <= cap
    if m < cutoff:
        u = 0
    else:
        u = min(n, int(reserve) + floor_ratio(cap - int(reserve) * m))
    print(g, n, cap, m, u, n - u)
    return cap, u, n - u


def audit():
    full = transition("all")
    for part in (classes, sites):
        assert transition(*part) == full
        for g in part:
            assert int(data[g]["n"]) == sum(transition(g).values())
    assert all(i <= 3 for i, j in transition("equal"))
    assert all(i > 3 >= j for i, j in transition("near"))
    assert all(j > 3 for i, j in transition("fixed", "pack"))
    assert transition("fixed", "pack") == transition("hard")
    assert sum(full.values()) == 1141 and full[0, 0] == 123 and full[3, 0] == 1
    assert sum(n for (i, j), n in full.items() if i != j) == 87
    assert sum((i - j) * n for (i, j), n in full.items()) == 113
    assert sum(n for (i, j), n in full.items() if i > j > 3) == 16
    for name, expected in [("all", (958, 1028, 835)), ("long", (781, 851, 781))]:
        t = transition(name)
        assert (
            tuple(
                sum(n for (i, j), n in t.items() if test(i, j))
                for test in [
                    lambda i, j: i <= 3,
                    lambda i, j: j <= 3,
                    lambda i, j: 0 < i <= 3,
                ]
            )
            == expected
        )
    stability = groups("stability")["all"]
    assert [int(stability[k]) for k in ("e_4", "e_3")] == [396, 126]
    structure = groups("structure")["all"]
    assert (
        1141 - int(structure["some_inside"]),
        1141 - int(structure["both_inside"]),
    ) == (3, 23)
    assert int(structure["can_shorten"]) == 0
    sample = groups("sample")
    assert [int(sample[g]["over3"]) for g in ("mixed", "single_id")] == [9, 174]
    assert (
        F("19.55")
        < F(sample["mixed"]["E_m_p50"]) / F(sample["single_id"]["E_m_p50"])
        < F("19.65")
    )
    print("PASS support counts and archived subgroup comparisons")
    print("group n sum_cap_nm max_nm upper_undecided lower_reusable")
    for part, reserve, expected in [
        (sites, False, [6, 20, 14, 12]),
        (sites, True, [6, 20, 13, 12]),
        (classes, True, [15, 28, 4, 3]),
    ]:
        caps, uncertain, retained = zip(*(bound(g, reserve) for g in part))
        assert sum(caps) == 38620000
        assert list(uncertain) == expected
        assert sum(retained) == 1141 - sum(expected)
        print("reserve max", reserve, "lower bound", sum(retained), "/ 1141")
    assert sum(retained) == 1091
    print("PASS aggregate consequences only. No per-segment replication.")


if __name__ == "__main__":
    check_examples()
    audit()
