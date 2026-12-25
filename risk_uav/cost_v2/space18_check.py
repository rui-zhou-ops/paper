"""Public integer proofs, arithmetic, cross-checks, time summaries and offline report."""

from pathlib import Path
import hashlib, json, csv
from collections import Counter
from math import comb
from itertools import combinations
import space18_triangle as triangle
import space18_bounds as bounds
import space18_helly as helly
import space18_theory as theory
import space18_skips as skips
import space18_force as force
import space18_tail as tail
import space18_times as times
import space18_view as view
from space18_alternate import rad

ROOT = Path(__file__).resolve().parent
P = triangle.P
sites = times.SITES


def receipt():
    files = (
        list(ROOT.glob("SPACE18*.md"))
        + list(ROOT.glob("space18_*.py"))
        + list(P.glob("*"))
        + [ROOT / "results/space17/receipt.json"]
    )
    return {
        p.relative_to(ROOT)
        .as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n"))
        .hexdigest()
        for p in sorted(files)
        if p.is_file() and p != P / "receipt.json"
    }


def read(name):
    return times.rows(P / (name + ".csv"))


def ints(x, keys):
    return tuple(int(x[k]) for k in keys.split())


def add(data, keys):
    values = {x["site"]: x for x in data}
    assert set(values) == set(sites) | {"all"}
    for k in keys.split():
        assert int(values["all"][k]) == sum(int(values[s][k]) for s in sites)
    return values


def proof():
    triangle.check()
    helly.test()
    skips.check()
    theory.test()
    force.test()
    tail.test()
    z = bounds.check()
    assert times.encode(z) == (P / "bounds.csv").read_text(encoding="utf8")
    assert len(z) == 32 and sum(x["old_low"] == x["old_high"] for x in z) == 14
    assert sum(x["low"] == x["high"] for x in z) == 22
    assert sum((x["old_low"], x["old_high"]) != (x["low"], x["high"]) for x in z) == 14
    for x in z:
        if x["cm"] == 10:
            assert (x["low"], x["high"]) == {
                2: (49, 49),
                3: (33, 33),
                4: (24, 24),
                5: (11, 16),
            }[x["r"]]
    count = Counter()
    for a in read("scalar_lp"):
        n, r, t, k = ints(a, "n r threshold_cm cases")
        m = (n - 1) // 2
        if a["kind"] == "max":
            assert k == comb(n, r)
            value = rad(m, r)
        else:
            assert k == 1 and t in [1000, 2000]
            value = t + rad(m, n) - rad(m, r)
        assert abs(float(value) - float(a["target"])) < 1e-8
        assert (
            abs(float(value) - float(a["lp"])) < 1e-8
            and abs(float(a["error_cm"])) < 1e-8
        )
        count[a["kind"]] += k
    assert count == {"max": 8174, "lift": 48}
    rank = read("rank")
    assert [int(x["r"]) for x in rank] == list(range(5, 41))
    assert sum(int(x["systems"]) for x in rank) == 846
    for x in rank:
        r, k, q = ints(x, "r systems rank")
        assert k == r + 1 and q == 2 * r - 1 and float(x["residual"]) < 1e-7
        assert (
            float(x["lam"]) > 0
            and abs(float(x["lam"]) * 16 * (1 + float(x["B"])) ** 2 - 1) < 1e-10
        )
    print("LP and finite rank summaries checked")


def timing():
    compare = {}
    for prefix, modes in [("", times.MODES), ("thin_", times.THIN)]:
        z = times.summarize(read(prefix + "times"), MODES=modes)
        assert times.encode(z) == (P / (prefix + "summary.csv")).read_text(
            encoding="utf8"
        )
        for x in z:
            suite, tag, site, m = x["suite"], x["threshold"], x["site"], x["mode"]
            k = suite, tag, site
            cols = ints(x, "items answer calls single")
            assert compare.setdefault(k, cols) == cols
            if m in ("reuse", "screen", "line"):
                extra = ints(x, " ".join(times.COUNTS))
                assert compare.setdefault((*k, m), extra) == extra
        base = [x for x in z if x["site"] == "all" and x["mode"] == "screen"]
        assert sum(int(x["calls"]) for x in base) == 39857
        assert sum(int(x["items"]) for x in base) == 37963
    for t, expected in [("10000000", [0, 1, 65, 9]), ("20000000", [0, 0, 11, 2])]:
        assert [compare["cuts", t, s][1] for s in sites] == expected
    print("3600 time records, balance, counts and 450 summaries checked")


def grids():
    x = read("grids")
    g = add(x, " ".join(k for k in x[0] if k != "site"))
    a = add(read("affine"), "windows line cuts_line")
    b = add(
        read("time_lp"),
        "given covered rational excluded open cuts_known cuts_new cuts_optimistic",
    )
    for s in g:
        u = g[s]
        v = b[s]
        w = a[s]
        assert u["windows"] == w["windows"]
        assert v["given"] == u["any"] and v["cuts_known"] == u["cuts_any"]
        assert int(v["open"]) == 0 and sum(
            ints(v, "given covered rational excluded")
        ) == int(u["windows"])
        assert int(u["old"]) <= int(u["affine"]) <= int(w["line"]) <= int(v["given"])
        assert (
            int(v["cuts_new"])
            == int(v["cuts_optimistic"])
            <= int(w["cuts_line"])
            <= int(u["base"])
        )
    assert ints(
        g["all"],
        "sequences positions windows hundred hundred10 hundred20 coarse_help old affine main any",
    ) == (1141, 58946, 53732, 9437, 8787, 9315, 0, 71, 251, 50933, 51011)
    assert ints(a["all"], "line cuts_line") == (285, 11118)
    assert ints(b["all"], "covered rational excluded cuts_new") == (413, 51, 2257, 9263)
    return g, b


def actual(g, b):
    def subset(x, **kw):
        return [a for a in x if all(a[k] == str(v) for k, v in kw.items())]

    def key(a):
        return tuple(a[k] for k in ("suite", "site", "group"))

    def group(name):
        return {key(x): x for x in read(name)}

    initial, extended, closed = map(group, ["rigidity", "extend", "closure"])
    assert initial.keys() == extended.keys() == closed.keys()
    for k, x in closed.items():
        z = extended[k]
        y = initial[k]
        assert z["items"] == y["items"] == x["items"]
        assert int(x["items"]) == sum(ints(x, "exact extra rigid strict fine open"))
        assert (
            int(z["proven"])
            == int(x["exact"])
            == sum(ints(z, "zero pair triple added2 added3"))
        )
        assert int(z["proven"]) == int(y["proven"]) + sum(ints(z, "added2 added3"))
        assert sum(ints(z, "lower speed inside outside unresolved proven")) == int(
            z["items"]
        )
        assert int(x["open"]) == int(
            k[0] == "six" and k[1] in ("08", "all") and k[2] in ("lt5", "all")
        )
    for tag in ("six", "original"):
        for s in (*sites, "all"):
            x = closed[tag, s, "all"]
            assert x["items"] == g[s]["windows" if tag == "six" else "sequences"]
            for f in "items exact extra rigid strict fine open".split():
                assert int(x[f]) == sum(
                    int(closed[tag, s, a][f])
                    for a in ("lt5", "ge5")
                    if (tag, s, a) in closed
                )
                if s == "all":
                    assert int(x[f]) == sum(
                        int(closed[tag, i, "all"][f]) for i in sites
                    )
    assert ints(closed["original", "all", "all"], "exact strict rigid fine open") == (
        958,
        137,
        44,
        2,
        0,
    )
    assert ints(closed["six", "all", "all"], "exact strict rigid fine open") == (
        45136,
        6691,
        1732,
        172,
        1,
    )
    assert ints(read("tail")[0], "previous_open strict remaining") == (1, 1, 0)
    stats = "windows le10um pass1000 fail1000 open1000 pass10000 fail10000 open10000 pass100000 fail100000 open100000"
    fine = read("precise")
    assert len(fine) == 150
    for i, j in combinations(range(3, 7), 2):
        for cat in ("all", "ge5", "lt5", "excluded", "covered"):
            z = add(subset(fine, start=i, end=j, group=cat), stats)
            for s, x in z.items():
                n = int(x["windows"])
                if cat in ("all", "ge5", "lt5"):
                    assert n == int(closed.get(("six", s, cat), {"items": 0})["items"])
                else:
                    d = int(b[s]["excluded"])
                    assert n == (d if cat == "excluded" else int(g[s]["windows"]) - d)
                for T in ("1000", "10000", "100000"):
                    assert int(x["open" + T]) == 0 and n == int(x["fail" + T]) + int(
                        x["pass" + T]
                    )
                if n:
                    assert 0 <= int(x["max_low"]) <= int(x["max_high"])
        (x,) = subset(fine, start=i, end=j, group="all", site="all")
        if j == 6:
            assert (
                ints(x, "fail1000 fail10000 max_low max_high")
                == {
                    3: (4282, 321, 38040786, 38040801),
                    4: (374, 0, 6785517, 6785526),
                    5: (16, 0, 1766597, 1766615),
                }[i]
            )
            old = read("actual" + (str(i) if i < 5 else ""))
            for row in old:
                (y,) = subset(
                    fine, start=i, end=6, group=row["group"], site=row["site"]
                )
                assert row["windows"] == y["windows"]
                for T in ("1000", "10000", "100000"):
                    for t in ("pass", "fail"):
                        assert int(y[t + T]) >= int(row[t + T])
        else:
            for y in subset(read("gain"), start=i, end=j):
                (z,) = subset(fine, start=i, end=j, group="all", site=y["site"])
                for T in ("1000", "10000", "100000"):
                    assert (
                        int(y["gain" + T])
                        <= int(z["fail" + T])
                        <= int(y["gain" + T]) + int(y["open" + T])
                    )
    for y in read("reasons"):
        (x,) = subset(fine, start=3, end=6, site=y["site"], group=y["group"])
        (old,) = subset(
            read("reasons_raw"), site=y["site"], group=y["group"], bound=y["bound"]
        )
        for T in ("1000", "10000", "100000"):
            assert y["open" + T] == "0" and int(y["pass" + T]) >= int(old["pass" + T])
            if y["bound"] == "both":
                assert x["pass" + T] == y["pass" + T]
    size = {r["group"]: r for r in times.rows(ROOT / "results/space17/sizes.csv")}
    for s, expected in zip(
        (*sites, "all"),
        [
            (15, 12, 5, 0),
            (27, 40, 3, 0),
            (18, 30, 3, 0),
            (10, 19, 0, 1),
            (70, 101, 11, 1),
        ],
    ):
        n = int(closed["original", s, "all"]["exact"])
        x = size[s]
        assert (sum(ints(x, "k0 k1 k2 k3")) - n, *ints(x, "k4 k5 k6")) == expected
        assert n + sum(expected) == int(x["paths"])
    print("road aggregate counts, six-position and equality classifications checked")


def check():
    if not __debug__:
        raise ValueError("Enable assertions")
    proof()
    timing()
    actual(*grids())
    refs = list(
        csv.DictReader(
            (P / "literature.tsv").read_text(encoding="utf8").splitlines(),
            delimiter="\t",
        )
    )
    assert {(int(x["query"]), int(x["rank"])) for x in refs} == {
        (i, j) for i in range(1, 25) for j in range(1, 21)
    }
    assert len(refs) == 480 and len({x["DOI"] for x in refs}) == 457
    assert len((P / "queries.txt").read_text(encoding="utf8").splitlines()) == 40
    assert view.render() == (P / "index.html").read_text(encoding="utf8")
    assert receipt() == json.loads((P / "receipt.json").read_bytes())
    print("SPACE18 public checks OK. No individual road observations read.")


if __name__ == "__main__":
    check()
