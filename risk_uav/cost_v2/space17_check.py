"""Public arithmetic and rational proof replay, no private input or optimizer."""

import csv, json, hashlib, itertools
from pathlib import Path
import space17_verify as pv
import space17_view as view
from space17_view import read, P

ROOT = Path(__file__).resolve().parent


def receipt():
    files = (
        list(ROOT.glob("SPACE17*.md"))
        + list(ROOT.glob("space17_*.py"))
        + list(P.glob("*"))
        + [ROOT / "results/space16/receipt.json"]
    )
    return {
        p.relative_to(ROOT)
        .as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n"))
        .hexdigest()
        for p in sorted(files)
        if p.is_file() and p != P / "receipt.json"
    }


def inverse_test():
    # Independent exhaustive check of inverse-budget identity on small step functions.
    profiles = [
        tuple(reversed(t)) + (0,)
        for t in itertools.combinations_with_replacement(range(5), 3)
    ]
    cases = 0
    for x in profiles:
        for y in profiles:
            if any(a > b for a, b in zip(x, y)):
                continue
            for floor, d in itertools.product(range(3), repeat=2):
                need = max(
                    [0] + [y[min(k + d, 3)] - max(floor, x[k]) for k in range(4)]
                )

                def cost(v, t):
                    return sum(z > t for z in v)

                for e in range(5):
                    gap = max(
                        [0] + [cost(y, t + e) - cost(x, t) for t in range(floor, 5)]
                    )
                    assert (gap <= d) == (e >= need)
                    cases += 1
    print("monotone inversion cases", cases)


def take(r, *keys):
    return tuple(int(r[k]) for k in keys)


def check():
    if not __debug__:
        raise ValueError("enable assertions")
    assert receipt() == json.loads((P / "receipt.json").read_bytes())
    assert view.render() == (P / "index.html").read_text(encoding="utf8")
    assert [dict(zip(d, map(str, d.values()))) for d in pv.check()] == read("bounds")
    inverse_test()
    for p in P.glob("*.csv"):
        assert not set(read(p.stem)[0]) & {
            "path",
            "seq",
            "obj",
            "tx",
            "ty",
            "label",
            "stamp",
            "answer",
            "frame",
        }
    size = {r["group"]: r for r in read("sizes")}
    sites = ["08", "09", "10", "13"]
    assert set(size) == set(sites + ["all", "long", "single", "multi", "over10"])
    ks = ["k" + str(i) for i in range(7)]
    assert take(size["all"], "paths", "paired", "quads", *ks) == (
        1141,
        58946,
        5481207739,
        124,
        0,
        3,
        901,
        101,
        11,
        1,
    )
    for name, v in size.items():
        assert sum(take(v, *ks)) == int(v["paths"])
    for key in ["paths", "paired", "quads", "short"] + ks:
        for grp in (sites, ["single", "multi"]):
            assert int(size["all"][key]) == sum(int(size[s][key]) for s in grp)
    methods = {(r["group"], r["method"]): r for r in read("accuracy")}
    assert len(methods) == 90
    cert = {(r["group"], r["method"]): r for r in read("certified")}
    assert len(cert) == 27
    for g in size:
        for r in (3, 4, 5):
            assert int(methods[g, "opt" + str(r)]["lt1000um"]) == sum(
                take(size[g], *ks[: r + 1])
            )
        for z in ["lt1000um", "lt10000um", "lt100000um"]:
            assert (
                int(cert[g, "plain"][z])
                <= int(cert[g, "signed"][z])
                <= int(cert[g, "bridge"][z])
                <= int(methods[g, "dual4"][z])
            )
            for m in ("uniform", "chord", "tight", "dual4"):
                assert int(methods[g, m][z]) <= int(methods[g, "opt4"][z])
    for v in (methods, cert):
        for (g, m), r in v.items():
            a, b, c = take(r, "lt1000um", "lt10000um", "lt100000um")
            assert 0 <= a <= b <= c <= int(size[g]["paths"])
            if g == "all":
                for z in ["lt1000um", "lt10000um", "lt100000um"]:
                    assert int(r[z]) == sum(int(v[s, m][z]) for s in sites)
    assert take(methods["all", "opt4"], "lower_max_um", "upper_max_um") == (5567, 5571)
    assert take(methods["all", "uniform"], "lt1000um") == (191,)
    pack = read("packings")
    assert all(int(r["must"]) <= int(r["disjoint"]) == int(r["kappa"]) for r in pack)
    for r in (4, 5, 6):
        assert sum(int(p["count"]) for p in pack if int(p["kappa"]) == r) == int(
            size["all"]["k" + str(r)]
        )
    tables = {r["group"]: r for r in read("windows")}
    all0 = tables["all"]
    assert set(tables) == set(sites + ["all"])
    for k in all0.keys() - {"group"}:
        assert int(all0[k]) == sum(int(tables[s][k]) for s in sites)
    for g, z in tables.items():
        assert int(z["windows"]) == sum(take(z, "small", "q2", "q3", "q4"))
        assert int(z["wide2"]) - int(z["local42"]) == int(g in ["09", "all"])
    assert take(
        all0, "windows", "mm_windows", "full", "wide", "local4", "wide2", "local42"
    ) == (3099910, 4230, 89, 89, 88, 89, 88)
    z = read("transition")[0]
    assert (
        int(z["t2"]) - int(z["t1"])
        == 2704
        < int(z["zero_lo"])
        <= int(z["zero_hi"])
        == 2709
    )
    assert take(z, "positive_hi", "other_hi", "omega_lo", "omega_hi") == (
        3,
        9,
        2783,
        2787,
    )
    t = list(
        csv.DictReader(
            (P / "literature.tsv").read_text(encoding="utf8").splitlines(),
            delimiter="\t",
        )
    )
    assert len(t) == 240 and len({r["DOI"] for r in t}) == 234
    assert len((P / "queries.txt").read_text(encoding="utf8").splitlines()) == 30
    print("SPACE17 public proof and summaries OK. Private road witnesses not loaded.")


if __name__ == "__main__":
    check()
