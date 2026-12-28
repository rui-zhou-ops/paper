"""Post-lock scoring only. Never imported by any proposal."""

from pathlib import Path
import csv, json, sys, hashlib
from statistics import median
from space19l_core import F, METHODS

REF = "3abb4d47ee302f6a15d4ebbe3331a967d728a09fd7957713e8b2933d2623f9f6"


def save(file, rows):
    with file.open("x", newline="", encoding="utf8") as f:
        wr = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)


def read(root, dest):
    lock = json.loads((dest / "lock.json").read_bytes())
    payload = (dest / "private.json").read_bytes()
    assert hashlib.sha256(payload).hexdigest() == lock["sha256"]
    X = json.loads(payload)
    ref = root / "space19i" / "bench"
    b = (ref / "private_0.jsonl").read_bytes()
    assert (
        hashlib.sha256(b).hexdigest()
        == REF
        == json.loads((ref / "lock.json").read_bytes())["files"][0]
    )
    R = {r["path"]: r["z"] for r in map(json.loads, b.splitlines()) if r["m"] == "I2"}
    assert len(X) == len(R) == len(set(x["path"] for x in X)) == 1141
    for x in X:
        z = R[x["path"]]
        W = z["W"]
        x["W"] = W
        x["k"] = len(z["S"])
        w = x["w"]
        assert z["complete"] and 0 <= z["U"] - z["L"] < 10**6
        assert x["k"] <= W <= w and x["k"] <= x["k0"]
        for m in METHODS:
            h, b = x[m]
            assert W <= h <= w, (m, W, h, w)
            if b is not None:
                x[m][1] = F(b)
        if w >= 4 and not x["small"]:
            assert x["B1"][1] >= x["B2"][1] >= x["B3"][1] >= x["B3s"][1] >= x["C0"][1]
            assert x["Cmass"][1] >= x["Cbest"][1] >= 0
        for m in ["B1", "B2", "B3", "B3s"]:
            x[m + "u"] = [
                min(x[m][0], x["B0"][0]),
                min(x[m][1], x["B0"][1]) if x[m][1] != None else None,
            ]
        x["ref"] = [W, None]
        x["union"] = [min(x[m][0] for m in METHODS), None]
    assert sum(x["k"] > 3 for x in X) == 113 and sum(x["W"] for x in X) == 4394
    assert sum(x["w"] for x in X) == 4569 and sum(x["k0"] for x in X) == 3287
    assert sum(x["k"] for x in X) == 3174 and sum(x["finite"] for x in X) == 490
    assert not any(x["B1u"][0] < x["w"] for x in X if x["w"] >= 4)
    return X, lock


def summary(X, lock, out):
    groups = {
        "all": X,
        **{s: [x for x in X if x["site"] == s] for s in ("08", "09", "10", "13")},
        "positive": [x for x in X if x["w"]],
        "eligible": [x for x in X if x["w"] >= 4],
        "hard": [x for x in X if x["k"] > 3],
        "finite": [x for x in X if x["finite"]],
        "infinite": [x for x in X if x["w"] and not x["finite"]],
        "opportunity": [x for x in X if x["w"] > x["W"]],
    }
    result = []
    ratios = []
    for g, L in groups.items():
        for m in (*METHODS, "B1u", "B2u", "B3u", "B3su", "union", "ref"):
            A = [x for x in L if x["w"] >= 4]
            v = [x[m][1] for x in A if x[m][1] is not None]

            def num(t):
                return "%.12g" % float(t)

            result.append(
                dict(
                    group=g,
                    method=m,
                    count=len(L),
                    positive=sum(x["w"] > 0 for x in L),
                    eligible=len(A),
                    below_eta=sum(x["small"] for x in L),
                    opportunity=sum(x["w"] > x["W"] for x in L),
                    eligible_opportunity=sum(x["w"] > x["W"] for x in A),
                    shorter=sum(x[m][0] < x["w"] for x in L),
                    at_w_minus_1=sum(t < 1 for t in v) if v else "",
                    missed=sum(x[m][0] == x["w"] > x["W"] for x in L),
                    shortest_among_gains=sum(x[m][0] == x["W"] < x["w"] for x in L),
                    original=sum(x["w"] for x in L),
                    total=sum(x[m][0] for x in L),
                    direct=sum(x["W"] for x in L),
                    min_mm=num(min(v)) if v else "",
                    median_mm=num(median(v)) if v else "",
                    max_mm=num(max(v)) if v else "",
                )
            )
        for m, b in [
            ("B2", "B1"),
            ("B3", "B2"),
            ("B3s", "B3"),
            ("C0", "B3s"),
            ("Cbest", "Cmass"),
            ("B3su", "B1u"),
        ]:
            v = [x[m][1] / x[b][1] for x in A if x[b][1]]
            if v:
                ratios.append(
                    dict(
                        group=g,
                        new=m,
                        base=b,
                        comparable=len(v),
                        better=sum(t < 1 for t in v),
                        median_ratio=num(median(v)),
                        min_ratio=num(min(v)),
                    )
                )
    times = []
    for m in METHODS:
        v = [sum(x["times"][m][j] for x in X) for j in range(3)]
        times.append(
            dict(
                method=m,
                round1_ns=v[0],
                round2_ns=v[1],
                round3_ns=v[2],
                median_ns=median(v),
            )
        )
    for name, t in lock["ns"].items():
        times.append(
            dict(method=name, round1_ns=t, round2_ns="", round3_ns="", median_ns="")
        )
    out.mkdir(exist_ok=True)
    joint = []
    for group, L in groups.items():
        both = sum(x["k"] < x["k0"] and x["W"] < x["w"] for x in L)
        k = sum(x["k"] < x["k0"] for x in L)
        w = sum(x["W"] < x["w"] for x in L)
        joint.append(
            dict(
                group=group,
                count=len(L),
                both=both,
                size_only=k - both,
                window_only=w - both,
                neither=len(L) - k - w + both,
            )
        )
    save(out / "overlap.csv", joint)
    for f, data in [("windows", result), ("ratios", ratios), ("time", times)]:
        save(out / (f + ".csv"), data)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Assertions required")
    root, src, out = map(Path, sys.argv[1:])
    summary(*read(root, src), out)
