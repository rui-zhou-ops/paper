"""Offline public audit. Does not reconstruct private reference centers or pairings."""

import csv, json, hashlib, math
from collections import Counter, defaultdict
from pathlib import Path
import space16_view as view
import space16_proof as proof

ROOT = Path(__file__).resolve().parent
P = ROOT / "results/space16"
read = view.read


def receipt():
    files = (
        list(ROOT.glob("SPACE16*.md"))
        + list(ROOT.glob("space16_*.py"))
        + list(P.glob("*"))
        + [ROOT / "results" / s / "receipt.json" for s in ("space14", "space15")]
    )
    return {
        p.relative_to(ROOT)
        .as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n"))
        .hexdigest()
        for p in sorted(files)
        if p.is_file() and p != P / "receipt.json"
    }


def take(row, *keys):
    return tuple(int(row[k]) for k in keys)


def key(row):
    return take(row, "v", "a", "cm")


def combine(rows, field):
    # Re-derive "at most k" by allocating up to k slots across nonzero paths.
    profile = [0]
    for r in rows:
        v = list(map(int, r[field].split()))
        assert v[-1] == 0 and all(a >= b and a > 0 for a, b in zip(v, v[1:]))
        for _ in range(int(r["count"])):
            profile = [
                min(
                    profile[min(k - j, len(profile) - 1)] + v[j]
                    for j in range(min(len(v), k + 1))
                )
                for k in range(len(profile) + len(v) - 1)
            ]
    return profile


def at(x, i):
    return x[min(i, len(x) - 1)]


def check():
    if not __debug__:
        raise ValueError("enable assertions")
    assert receipt() == json.loads((P / "receipt.json").read_bytes())
    proof.test()
    assert view.render() == (P / "index.html").read_text(encoding="utf8")
    for f in P.glob("*.csv"):
        assert (
            not {
                "path",
                "frame",
                "obj",
                "seq",
                "tx",
                "ty",
                "label",
                "answer",
                "stamp",
                "id",
                "x",
                "y",
            }
            & read(f.stem)[0].keys()
        )
    refs = list(
        csv.DictReader(
            (P / "literature.tsv").read_text(encoding="utf8").splitlines(),
            delimiter="\t",
        )
    )
    assert len(refs) == 260 and len({r["DOI"] for r in refs}) == 255
    assert len((P / "queries.txt").read_text(encoding="utf8").splitlines()) == 43
    hist = defaultdict(list)
    for r in read("histograms"):
        hist[key(r)].append(r)
    results = defaultdict(list)
    for r in read("frontier"):
        results[key(r)].append(take(r, "k", "lower_3", "exact"))
    data = {(key(r), r["group"]): r for r in read("sensitivity")}
    assert (
        len(data) == 288
        and len(hist) == len(results) == 36
        and len(read("frontier")) == 1718
    )
    cases = {(v, a, t) for v in (20, 30, 40) for a in (4, 8, 12) for t in (1000, 2000)}
    cases.update(
        (30, 8, t + d)
        for t in (1000, 2000)
        for d in (1, -1, 10, -10, 50, -50, 100, -100)
    )
    cases.update([(30, 8, 500), (30, 8, 1500)])
    assert cases == set(hist) == set(results)
    curves = {}
    mismatch = Counter()
    for cfg in sorted(hist):
        z = hist[cfg]
        x = combine(z, "profile")
        w = combine(z, "weak")
        curves[cfg] = x
        assert results[cfg] == [(i, at(w, i), v) for i, v in enumerate(x)]
        for i, b, v in results[cfg]:
            assert b <= v <= b + 1
            if b < v:
                mismatch[cfg] += 1
        q = data[cfg, "all"]
        assert take(q, "paths", "paired", "active") == (
            1141,
            58946,
            sum(int(r["count"]) for r in z),
        )
        assert take(q, "C", "scalar", "F_weak", "F0", "F5", "F10", "F20") == (
            len(x) - 1,
            len(w) - 1,
            w[0],
            x[0],
            at(x, 5),
            at(x, 10),
            at(x, 20),
        )
        for k in [
            "paths",
            "paired",
            "active",
            "pair",
            "scalar",
            "C",
            "F_weak",
            "F0",
            "extra",
            "refined",
            "tasks",
        ]:
            for groups in [
                ("08", "09", "10", "13"),
                ("without10", "10"),
                ("single", "multi"),
            ]:
                assert sum(int(data[cfg, s][k]) for s in groups) == int(q[k])
        assert take(data[cfg, "single"], "C", "F0", "active") == (0, 0, 0)
        assert (
            0
            <= float(q["E_lower"])
            <= float(q["E_upper"])
            <= float(q["E_lower"]) + 1e-5
        )
    assert mismatch == {(30, 8, 1001): 5, (30, 8, 1500): 20}
    assert [
        sum(int(data[c, "all"][k]) for c in cases)
        for k in ["active", "extra", "refined"]
    ] == [625, 10, 5]
    for c, x in curves.items():
        for d, y in curves.items():
            if all(a <= b for a, b in zip(c, d)):
                assert len(y) <= len(x) and all(b <= a for a, b in zip(x, y))
    old = list(
        csv.DictReader(
            (P.parent / "space14" / "frontier.csv")
            .read_text(encoding="utf8")
            .splitlines()
        )
    )
    assert len(old) == 90
    for r in old:
        t, k, l, u = take(r, "threshold", "budget", "lower", "upper")
        assert l == u == curves[30, 8, 100 * t][k]
    # For all other profiles true triple costs are squeezed between equal bounds.
    # On the two exceptional profiles the only difference is at zero cuts.
    exceptional = sorted(
        (c, r["weak"], r["profile"], int(r["count"]))
        for c, rows in hist.items()
        for r in rows
        if r["profile"] != r["weak"]
    )
    assert exceptional == [
        ((30, 8, 1001), "6 5 4 3 2 1 0", "7 5 4 3 2 1 0", 1),
        ((30, 8, 1500), "0", "1 0", 1),
    ]
    assert sorted(take(r, "threshold_cm", "exempt") for r in read("local")) == [
        (1001, 6),
        (1500, 0),
    ]
    for r in read("local"):
        n, z, t, count = take(r, "n", "exempt", "threshold_cm", "triples")
        assert math.comb(n - z, 3) == count
        assert (
            float(r["triple_lo"])
            <= float(r["triple_hi"])
            <= t / 100
            < float(r["all_lo"])
            <= float(r["all_hi"])
        )
    g = {r["group"]: r for r in read("gaps")}
    cols = (
        "paths",
        "paired",
        "triples",
        "positive_min",
        "ge_1cm",
        "ge_10cm",
        "ge_50cm",
        "ge_100cm",
    )
    assert take(g["all"], *cols) == (1141, 58946, 138575798, 143, 22, 1, 1, 0)
    for k in cols:
        for groups in [
            ("08", "09", "10", "13"),
            ("without10", "10"),
            ("single", "multi"),
        ]:
            assert sum(int(g[s][k]) for s in groups) == int(g["all"][k])
    assert len(read("orders")) == 10
    for r in read("orders"):
        assert int(r["rechecked"]) == int(g[r["group"]]["ge_1cm"])
        assert float(r["max_hi_checked"]) < 0.01 and take(r, *cols[-4:]) == (0, 0, 0, 0)
    counts = Counter()
    for r in read("shift_rules"):
        counts[take(r, "cm", "delta_cm")] += int(r["paths"])
    assert len(counts) == 8 and sum(counts.values()) == 144
    expected = []
    for (t, d), n in sorted(counts.items()):
        assert n == int(data[(30, 8, t - d), "all"]["active"])
        b, p, w = (curves[30, 8, j] for j in (t + d, t, t - d))
        expected.extend((t, d, i, at(b, i), at(p, i), a) for i, a in enumerate(w))
    assert len(expected) == 396 and expected == [
        take(r, "cm", "delta_cm", "k", "best", "nominal", "worst")
        for r in read("robust")
    ]
    print(
        "OK: 36 scenarios, 1718 budget values, 90 prior values, 396 shift values; public arithmetic only"
    )


if __name__ == "__main__":
    check()
