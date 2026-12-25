"""Public-only aggregate checks. No sensor files, local predictions or private solves."""

import json, csv, hashlib, math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / "results/space13"


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read(name):
    with (P / (name + ".csv")).open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and all(
        r.get("site", "all") in ("all", "08", "09", "10", "13") for r in rows
    )
    return rows


def get(rows, **kw):
    (x,) = [r for r in rows if all(r[k] == str(v) for k, v in kw.items())]
    return x


def check():
    if not __debug__:
        raise ValueError("enable assertions")
    for name, sha in json.loads((P / "receipt.json").read_bytes()).items():
        assert digest(ROOT / name) == sha, name
    t = read("comparison")
    for r in t:
        k = get(
            t, site=r["site"], group=r["group"], threshold=r["threshold"], method="K"
        )
        assert int(r["over"]) == int(r["common"]) + int(r["only_other"])
        assert int(k["over"]) == int(r["common"]) + int(r["only_K"])
        if r["site"] == "all" and r["group"] == "all":
            h = [
                s
                for s in t
                if s["site"] != "all"
                and all(s[p] == r[p] for p in ("threshold", "group", "method"))
            ]
            for col in ("n", "over", "common", "only_K", "only_other", "hit"):
                assert sum(int(s[col]) for s in h) == int(r[col])
            assert math.isclose(
                sum(int(s["n"]) * float(s["mean"]) for s in h) / 58946, float(r["mean"])
            )
    for r in read("terms"):
        assert (
            abs(sum(float(v) for k, v in r.items() if k.endswith("_share")) - 1) < 1e-6
        )
    for thr, expected in [
        (10, [331, 302, 303, 306, 312, 320]),
        (20, [101, 99, 99, 100, 101, 100]),
    ]:
        assert [
            int(get(t, site="all", group="all", method=m, threshold=thr)["over"])
            for m in ["Y", "K", "before", "after", "isolate", "even"]
        ] == expected
    for name in ["cuts", "radius"]:
        rows = read(name)
        for r in rows:
            assert int(r["cuts"]) >= int(r["mandatory"])
            hi, lo = (
                ("max_feasible", "min_infeasible")
                if name == "cuts"
                else ("high", "low")
            )
            assert float(r[hi]) <= int(r["threshold"])
            assert not r[lo] or float(r[lo]) > int(r["threshold"])
        for opt, vals in (
            [("any", [75, 13]), ("change", [75, 13])]
            if name == "cuts"
            else [("0", [56, 11]), ("2", [36, 10])]
        ):
            for thr, n in zip(["10", "20"], vals):
                g = [
                    r
                    for r in rows
                    if r["threshold"] == thr and r.get("policy", r.get("extra")) == opt
                ]
                assert len(g) == 4 and sum(int(r["cuts"]) for r in g) == n
                assert sum(int(r["paths"]) for r in g) == 1141
                assert sum(int(r.get("paired", r.get("n"))) for r in g) == 58946
                if name == "radius":
                    lo = max(float(r["lower"]) for r in g)
                    hi = max(float(r["upper"]) for r in g)
                    assert (
                        0 <= hi - lo < 0.0001 and abs(lo + int(opt) - 28.71231) < 0.0001
                    )
    for r in read("returns"):
        assert sum(
            int(r[k]) for k in ["both_zero", "camera_only", "lidar_only", "both_hit"]
        ) == int(r["n"])
        assert int(r["strong_l"]) <= int(r["lidar_only"])
    for r in read("consistency"):
        assert (
            int(r["all3"])
            <= int(r["both"])
            <= int(r["turn"])
            <= int(r["bracket"])
            <= int(r["n"])
        )
        if r["site"] == "all" and r["sub"] == "all":
            assert (
                int(r["any_flag"])
                == {"over10": 146, "over20": 80, "all": 1926, "safe": 1780}[r["band"]]
            )
    rays = read("rays")
    for r in rays:
        if r["group"] != "all":
            continue
        for keys in [("flag", "quiet"), ("cross", "not_cross"), ("single", "mixed")]:
            sub = [
                v
                for v in rays
                if v["site"] == r["site"]
                and v["method"] == r["method"]
                and v["group"] in keys
            ]
            for col in ("n", "over10", "over20", "persist10", "persist20"):
                assert sum(int(v[col]) for v in sub) == int(r[col])
    print("Space 13 aggregate checks passed. No individual certificates verified.")


if __name__ == "__main__":
    check()
