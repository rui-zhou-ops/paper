"""Replay public arithmetic, proofs-by-example, plots and content digests using stdlib."""

from pathlib import Path
import csv, json, hashlib, math
from statistics import median
import space15_view as view
import space15_stress as stress
import space15_fold as fold
import space15_fast as fast
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
P = ROOT / "results/space15"
read = view.table


def receipt():
    previous = [ROOT / "results" / s / "receipt.json" for s in ["space7", "space14"]]
    include = (
        list(ROOT.glob("space15_*.py"))
        + list(ROOT.glob("SPACE15*.md"))
        + list(P.glob("*"))
        + previous
    )
    return {
        p.relative_to(ROOT)
        .as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n"))
        .hexdigest()
        for p in sorted(include)
        if p.is_file() and p != P / "receipt.json"
    }


def checks():
    if not __debug__:
        raise ValueError("enable assertions")
    assert json.loads((P / "receipt.json").read_bytes()) == receipt()
    assert view.render() == (P / "index.html").read_text(encoding="utf8")
    stress.test()
    fold.test()
    assert fold.folded(3, 16, 10, True) == ([3, 2, 2, 1, 1, 0], F(1, 32))
    for tau in (10, 20):
        assert fast.check(tau) == F(1, 65536)
    for filename in P.glob("*.csv"):
        r = read(filename.stem)
        assert r and not set(r[0]) & {
            "path",
            "frame",
            "stamp",
            "seq",
            "obj",
            "tx",
            "ty",
            "answer",
        }
    assert len(read("stress")) == 60
    for r in read("stress"):
        n, q = int(r["n"]), int(r["spikes"])
        j = int(r["vertices"])
        assert j == (3 * q if int(r["compressed"]) else n)
        assert int(r["m"]) == q and float(r["ms"]) > 0
        if r["method"] == "interval":
            assert int(r["tests"]) == j * (j + 1) // 2
    for a in ["conic", "cut"]:
        rows = [r for r in read("continuous") if r["method"] == a]
        t, rest = rows[0], rows[1:]
        assert t["site"] == "all" and {r["site"] for r in rest} == {
            "08",
            "09",
            "10",
            "13",
        }
        for key in ("paths", "positions", "within_mm", "disjoint"):
            assert sum(int(r[key]) for r in rest) == int(t[key])
        assert (int(t["paths"]), int(t["positions"]), int(t["disjoint"])) == (
            1141,
            58946,
            0,
        )
        assert int(t["within_mm"]) == (1141 if a == "conic" else 273)
        for key in ("max_lo", "max_hi", "worst_gap"):
            assert float(t[key]) == max(float(r[key]) for r in rest)
        assert (
            sum(int(r["runs"]) for r in read("status") if r["method"] == a) == 3 * 1141
        )
    for file, count in [("combo", 18), ("auto", 12)]:
        assert len(read(file)) == count
        for r in read(file):
            n = {"T10": (27, 102), "T20": (6, 19), "all": (33, 121)}[r["group"]]
            assert int(r["workloads"]) == n[0]
            assert (
                int(r["budgets"])
                == int(r["lower_match"])
                == int(r["constructed"])
                == n[int(r["scope"] == "all")]
            )
            assert 0 < float(r["core"]) <= float(r["total"])
    for t in read("screen"):
        method = t["method"]
        x = [w for w in read("sites") if w["method"] == method]
        assert [
            sum(int(w[k]) for w in x) for k in ("paths", "n", "active", "budgets")
        ] == [1141, 58946, 33, 121]
        v = [r for r in read("paired") if r["method"] == method]
        assert len(v) == 5
        for z in v:
            assert math.isclose(
                sum(float(z[k]) for k in ("edge", "core", "verify", "screen")),
                float(z["wall"]),
            )
        assert math.isclose(median(float(z["wall"]) for z in v), float(t["wall"]))
    for t in read("direct"):
        assert int(t["n"]) == int(t["timeout"]) + int(t["optimal"])
        assert int(t["verified_opt"]) <= int(t["optimal"]) - int(t["wrong_opt"])
        if t["group"] == "all":
            sub = [
                r
                for r in read("direct")
                if r["model"] == t["model"]
                and r["strong"] == t["strong"]
                and r["group"] != "all"
            ]
            for k in [
                "n",
                "optimal",
                "timeout",
                "incumbent",
                "wrong_opt",
                "bad_dual",
                "raw_exact",
                "rebuilt_exact",
                "verified_opt",
                "wall",
            ]:
                assert math.isclose(sum(float(v[k]) for v in sub), float(t[k]))
            assert (
                int(t["verified_opt"])
                == {"scip": [25, 115], "unit": [83, 121], "extend": [0, 4]}[t["model"]][
                    int(t["strong"])
                ]
            )
    assert len(read("reuse")) == 3
    for t in read("reuse"):
        assert int(t["n"]) == int(t["verified_opt"]) == 121 and int(t["carry"]) == 88
    prior = read("../space14/frontier")
    assert len(prior) == 90 and all(r["lower"] == r["upper"] for r in prior)
    print(
        "OK: 140 tiny covers x 4 variants, exact witnesses, 2 thresholds, 121 budgets, 4 dev sites, public tables, HTML and fingerprints."
    )


if __name__ == "__main__":
    checks()
