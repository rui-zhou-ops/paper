"""Standard-library public table audit and exact counterexample. No private inputs."""

import csv
from pathlib import Path
from statistics import median

BASE = Path(__file__).resolve().parent / "results"
P = BASE / "space19d"


def rows(name):
    with (P / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def check():
    if not __debug__:
        raise ValueError("Enable assertions")
    profile = {r["group"]: r for r in rows("profile")}
    a = {(r["group"], r["method"]): r for r in rows("accuracy")}
    key = lambda r: (r["series"], r["group"], r["method"], int(r["tol_um"]))
    online = {key(r): r for r in rows("online")}
    times = {key(r): r for r in rows("timing")}
    assert online.keys() == times.keys() and len(times) == 336
    assert len(a) == 84 and int(profile["hard"]["positions"]) == 5156
    for (g, m), z in a.items():
        n = int(profile[g]["count"])
        for s in ("1000", "10000", "100000"):
            assert (
                int(z["pass" + s]) + int(z["fail" + s]) == n
                and int(z["unknown" + s]) == 0
            )
            assert int(z["pass" + s]) <= int(a[g, "D6"]["pass" + s])
    for k, z in online.items():
        series, g, m, t = k
        n = int(z["count"])
        h = times[k]
        c = times[series, g, "D0", t]
        assert n == int(profile[g]["count"]) == int(z["certified"]) == int(h["count"])
        assert 0 <= float(z["width_max"]) < t
        assert int(z["pre"]) + int(z["reuse"]) + int(z["fallback"]) == n
        assert (
            int(z["size_sum"]) <= int(z["active_sum"]) <= int(profile[g]["positions"])
        )
        if t == 1000:
            assert int(z["size_sum"]) >= int(profile[g]["k_sum"])
        if m in ("D1", "D2", "D3", "D4", "D5"):
            assert int(z["pre_le4"]) <= int(a[g, m]["pass" + str(t)])
        ts = [float(h["s" + str(i)]) for i in (1, 2, 3)]
        assert median(ts) == float(h["median_s"])
        assert sum(v < float(c["s" + str(i)]) for i, v in enumerate(ts, 1)) == int(
            h["rounds_faster"]
        )
        if g == "all":
            assert int(h["rounds_faster"]) == 0
            for col in (
                "count",
                "certified",
                "pre",
                "fallback",
                "reuse",
                "active_sum",
                "size_sum",
                "shorter",
                "full",
                "sub",
                "ext",
                "le4",
            ):
                for part in (
                    ["08", "09", "10", "13"],
                    ["equal", "near", "hard"],
                    ["hard", "rest"],
                ):
                    assert sum(int(online[series, j, m, t][col]) for j in part) == int(
                        z[col]
                    )
    for z in rows("sizes"):
        q = online[key(z)]
        assert sum(int(z["size" + str(i)]) for i in range(8)) + int(z["larger"]) == int(
            z["count"]
        )
        assert sum(int(z["size" + str(i)]) for i in range(5)) == int(q["le4"])
    for z in rows("audit"):
        g = z["group"]
        q = online["extra", g, "D7", 1000]
        assert int(q["minimal"]) + int(z["over"]) == int(z["count"])
        assert (
            int(z["weak"]) + int(z["wrong"])
            == int(z["in_set"]) + int(z["outside_set"])
            == int(z["over"])
        )
        assert int(z["extra"]) + int(profile[g]["k_sum"]) == int(q["size_sum"])
        for m in ("D1", "D2", "D3", "D4"):
            assert int(z[m + "gap"]) == int(a[g, m]["pass1000"]) - int(
                online["main", g, m, 1000]["pre_le4"]
            )
            assert z[m + "gap"] == z[m + "upper"] == z[m + "low"]
    for z in rows("single"):
        assert z["turn_ge_k"] == z["turn_le_k"] == z["turn_equal"] == z["count"]
        assert int(z["min_shortage_L"]) >= 1000 > int(z["max_k_gap_U"])
        assert int(z["speed_zero"]) + int(z["speed_two"]) == int(z["count"])
        assert int(z["max_two_gap_U"]) < 1000
    mech = {r["group"]: r for r in rows("mechanism")}
    q = mech["hard"]
    assert q["W_eq_outer"] == q["turn_alone"] == q["speed_loss"] == "113"
    assert q["speed_alone"] == q["turn_loss"] == "0" and int(q["turn_drop_max_U"]) == 2
    assert sum(int(mech[g]["queries"]) for g in ("hard", "near")) == 2338
    assert int(profile["all"]["k_sum"]) == 3174
    print(
        "336 paired comparison cells, 84 capped cells, sizes, groups and diagnostic bounds OK"
    )


def example():
    # Positions in cm, h=.1s. Absolute steps <=300, second differences <=8.
    y = [0, 100, 0, 90]
    assert 2 * y[1] - y[0] - y[2] - 8 == 4 * 48
    for last in (36, 48):
        x = [48, 52, 48, last]
        assert max(abs(b - a) for a, b in zip(x, x[1:])) <= 300
        assert max(abs(a - 2 * b + c) for a, b, c in zip(x, x[1:], x[2:])) <= 8
        e = [abs(a - b) for a, b in zip(x, y)]
        assert max(e[:3]) == 48 and max(e) == (54 if last == 36 else 48)
    print(
        "Two optimal three-point fits. Full errors 54 and 48 cm, exact full optimum 48 cm."
    )


if __name__ == "__main__":
    check()
    example()
