"""Recompute every original and omitted-site estimate independently, without NumPy."""

from space3_check import ROOT, SITES, js, sha, same, table, verify_hashes
from statistics import mean

P = ROOT / "results/space12"
BASE = ROOT / "results/space10"


def verify():
    rec = js(P / "receipt.json")
    assert rec["source"] == sha(BASE / "sequences.csv") and rec["plan"] == sha(
        ROOT / "SPACE12_PLAN.md"
    )
    assert (
        rec["sites"] == list(SITES)
        and rec["replicates"] == 20000
        and rec["sequences"] == 49
    )
    verify_hashes(P, rec)
    rows = table(BASE, "position")

    def estimate(m, b, metric, omit):
        z = [
            r
            for r in rows
            if r["band"] == b and r["method"] == m and r["site"] not in ("all", omit)
        ]
        n = sum(int(v["n"]) for v in z)
        if metric == "macro":
            return mean(float(v["mean"]) for v in z)
        if metric == "pooled":
            return sum(float(v["mean"]) * int(v["n"]) for v in z) / n
        if metric == "maximum":
            return max(float(v["maximum"]) for v in z)
        return (
            1000
            * sum(int(v["over20" if metric == "per1000_20" else "over"]) for v in z)
            / n
        )

    for name, size in [("resample", 100), ("omit", 400)]:
        data = table(P, name)
        assert len(data) == size
        for r in data:
            f = lambda m: estimate(m, r["band"], r["metric"], r.get("omit"))
            same(
                f(r["method"]) - f(r["base"]),
                r["delta"] if name == "omit" else r["estimate"],
            )
            if name == "resample":
                assert float(r["lower"]) <= float(r["median"]) <= float(r["upper"])
                assert int(r["better"]) + int(r["worse"]) <= int(r["valid"]) <= 20000
    seq = table(BASE, "sequences")
    for r in table(P, "concentration"):
        counts = sorted(
            [
                int(v[r["metric"]])
                for v in seq
                if v["method"] == r["method"] and v["band"] == r["band"]
            ],
            reverse=True,
        )
        for k, f in [("events", 49), ("top", 1), ("top3", 3), ("top5", 5)]:
            same(r[k], sum(counts[:f]))
    print(
        "SPACE12 checks OK. All original and omitted-site estimates and concentration totals verified."
    )


if __name__ == "__main__":
    verify()
