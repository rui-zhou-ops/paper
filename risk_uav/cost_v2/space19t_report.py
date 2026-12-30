"""Post-lock aggregate comparison. No fitting or re-optimization."""

from space19m_report import opened, read, save, Path, sys
from fractions import Fraction as F
from hashlib import sha256
from collections import Counter
import json

S = 10**30
NM = S // 10**9
ETA = S // 1000


def compare(root, src, out):
    rows, lock = opened(src)
    base, _ = read(root, root / "space19l/private/run1")
    L = {r["path"]: r for r in base if r["w"] >= 4}
    M = {r["path"]: r for r in opened(root / "space19m/private/run1")[0]}
    P = {r["path"]: r for r in opened(root / "space19p/private/run1")[0]}
    folder = root / "space19r/private/run1"
    buf = (folder / "B.jsonl").read_bytes()
    assert sha256(buf).hexdigest() == (folder / "B.lock").read_text()
    Q = {p: v for p, *v in map(json.loads, buf.splitlines())}
    assert len(rows) == len(L) == len(P) == len(Q) == 568 and len(M) == 1141
    status = Counter()
    for u in rows:
        p = u["path"]
        z, m, b = L.pop(p), M[p], P[p]
        w, count, l, h, _ = Q[p]
        assert w == u["w"] == z["w"] == m["w"] == b["w"] and count == z["n"] - w + 2
        assert u["site"] == z["site"] == m["site"] == b["site"]
        lo, hi = u["lo"], u["hi"]
        q0, q1 = l * NM, h * NM
        assert 0 <= lo <= hi <= u["eh"] and lo <= q1
        gain = z["W"] < w
        assert u["eh"] - q0 < ETA if gain else u["el"] - q1 >= ETA
        assert lo == max(t["lo"] for t in u["parts"]) and hi == max(
            t["hi"] for t in u["parts"]
        )
        status.update(t["status"] for t in u["parts"])
        accept = u["result"] == "accept"
        exclude = u["result"] == "exclude"
        assert accept == (u["eh"] - lo < ETA) and exclude == (u["el"] - hi >= ETA)
        assert m["Inside"]["full"]
        u.update(
            gain=gain,
            hard=z["k"] > 3,
            inside=m["Inside"]["W"] < w,
            summed=b["result"] == "accept",
            sine=F(z["Cbest"][1]) < 1,
            multi=z["Cbest"][0] < w,
            clip=z["Cclip"][0] < w,
            xin=m["Xin"]["W"] < w,
            xout=m["Xout"]["W"] < w,
            hit=accept,
            excluded=exclude,
            unresolved=not (accept or exclude),
            gap=(max(0, q0 - hi), q1 - lo),
            true=(max(0, u["el"] - q1), u["eh"] - q0),
            loss=(max(0, u["el"] - hi), u["eh"] - lo),
            positive=q0 > hi,
        )
        assert not accept or u["inside"] and gain
    assert not L
    cats = {
        "all": rows,
        **{s: [u for u in rows if u["site"] == s] for s in ("08", "09", "10", "13")},
        "hard": [u for u in rows if u["hard"]],
        "w4": [u for u in rows if u["w"] == 4],
        "w5plus": [u for u in rows if u["w"] > 4],
        "miss": [u for u in rows if u["gain"] and u["excluded"]],
        "hit": [u for u in rows if u["hit"]],
    }
    labels = "gain inside summed sine multi clip xin xout hit excluded unresolved positive".split()
    table = [
        dict(
            group=g,
            n=len(G),
            blocks=sum(len(u["parts"]) for u in G),
            **{key: sum(u[key] for u in G) for key in labels}
        )
        for g, G in cats.items()
    ]
    paired = []
    for method in labels[1:8]:

        def count(x, y):
            return sum(u["hit"] == x and u[method] == y for u in rows)

        paired.append(
            dict(
                method=method,
                both=count(1, 1),
                single_only=count(1, 0),
                comparator_only=count(0, 1),
                neither=count(0, 0),
            )
        )
    bounds = []
    for g in ("all", "hit", "miss"):
        for label in ("true", "loss", "gap"):
            endpoints = [sorted(r[label][j] for r in cats[g]) for j in (0, 1)]
            lo, hi = [(a[(len(a) - 1) // 2]) for a in endpoints]
            bounds.append(
                dict(
                    group=g,
                    metric=label,
                    n=len(cats[g]),
                    median_lower_nm=lo // NM,
                    median_upper_nm=-(-hi // NM),
                )
            )
    timing = [
        dict(
            input_ns=lock["input_ns"],
            trial_ns=lock["trial_ns"],
            setup_ns=sum(u["times"][0] for u in rows),
            solve_ns=sum(u["times"][1] for u in rows),
            verify_ns=sum(u["times"][2] for u in rows),
            max_width_pm=-(-max(u["hi"] - u["lo"] for u in rows) // (S // 10**12)),
            **dict(status)
        )
    ]
    out.mkdir(exist_ok=False, parents=True)
    for name, t in [
        ("groups", table),
        ("paired", paired),
        ("bounds", bounds),
        ("diagnostic", timing),
    ]:
        save(out / (name + ".csv"), t)
        print((out / (name + ".csv")).read_text().strip())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    compare(*map(Path, sys.argv[1:]))
