"""Reload local certificates with no solver calls. Check squared rational inequalities."""

import json, sys
from fractions import Fraction as F
from space7_opt import load, Path, read, hashed, HERE


def sq(a):
    return sum(x * x for x in a)


def diff(a, b):
    return tuple(x - y for x, y in zip(a, b))


def validate(prior, risk, out):
    assert (
        hashed(prior / "observations.csv")
        == json.loads((HERE / "results/space7/numerical.json").read_bytes())[
            "references"
        ]
    )
    _, u = load(prior, risk)
    d = read(out / "full.csv")
    expected = {
        (int(a.path), int(a.threshold), int(a.k)): int(a.lower) for a in d.itertuples()
    }
    assert len(expected) == len(d) == 121
    bundle = json.loads((out / "solutions.json").read_bytes())
    assert not bundle["unresolved"]
    unit = bundle["unit"]
    assert type(unit) == int and unit > 0
    cert = bundle["solutions"]
    totals = {10: 0, 20: 0}
    for p, g in u.groupby("path"):
        t = [F(int(i), 1000000) for i in g.stamp]
        y = [tuple(map(F, row)) for row in g[["tx", "ty"]].to_numpy()]
        for T in totals:
            k = 0
            while k == 0 or (p, T, k) in expected:
                parts = cert.pop(f"{p}/{T}/{k}")
                assert 1 <= len(parts) <= k + 1
                idx = 0
                count = 0
                for chunk in parts:
                    assert len(chunk) > 0
                    prev = None
                    for j, point in enumerate(chunk):
                        assert len(point) == 2 and all(type(x) == int for x in point)
                        x = tuple(F(v, unit) for v in point)
                        count += int(sq(diff(x, y[idx])) > T * T)
                        if j:
                            h = t[idx] - t[idx - 1]
                            assert h > 0
                            v = tuple(a / h for a in diff(x, last))
                            assert sq(v) <= 900
                            if prev is not None:
                                assert (
                                    sq(diff(v, prev)) <= 16 * (t[idx] - t[idx - 2]) ** 2
                                )
                            prev = v
                        last = x
                        idx += 1
                assert idx == len(t) and count == expected.pop((p, T, k), 0)
                totals[T] += idx
                k += 1
    assert not cert and not expected and totals == {10: 63052, 20: 59478}
    print("exact rational readback passed", totals)
    return totals


if __name__ == "__main__":
    validate(*map(Path, sys.argv[1:]))
