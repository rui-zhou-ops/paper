"""Post-seal cross-checks. Publication outputs contain aggregates only."""

from space19r_dev import (
    old,
    BANDS,
    NEW,
    Path,
    sys,
    sha256,
    json,
    width,
    threadpool_limits,
)
from space19l_dev import feed
from space19p_bounds import SCALE, blocks, lower, upper, T
from collections import defaultdict
from math import isqrt
import csv

NM = SCALE // 10**9
SITES = ["08", "09", "10", "13"]


def records(folder, name):
    f = folder / (name + ".jsonl")
    raw = f.read_bytes()
    assert sha256(raw).hexdigest() == f.with_suffix(".lock").read_text()
    return list(map(json.loads, raw.splitlines()))


def save(out, name, rows):
    with (out / (name + ".csv")).open("x", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def profile(root, folder):
    X = records(folder, "C")
    assert len(X) == 1141 * 2 * len(NEW) and all(x[1] in NEW for x in X)
    for i in [0, 3]:
        X.extend(old(root, i))
    R = {}
    for p, t, m, z in X:
        assert z["complete"] and 0 <= z["U"] - z["L"] < t * 1000
        k, W, J = len(z["S"]), z["W"], width(z["S"])
        assert 0 <= k <= W <= J and (p, t, m) not in R
        R[p, t, m] = k, W, J
    assert len(R) == 1141 * 2 * len(BANDS)
    for p, t, m in R:
        assert R[p, t, "H2"] == R[p, t, "H3"]
    return R


def join(root, folder):
    raw = root / "space19p/private/run1"
    payload = (raw / "private.json").read_bytes()
    assert (
        sha256(payload).hexdigest()
        == json.loads((raw / "lock.json").read_bytes())["sha256"]
        == ("ae2ee009d920e7751ddafe53e2142cad76510ca3d403fc6913724f990d48d44b")
    )
    P = {z["path"]: z for z in json.loads(payload)}
    B = {p: row for p, *row in records(folder, "B")}
    assert len(B) == len(P) == 568
    R = profile(root, folder)
    data = {}
    for p, site, y, h, c in feed(root):
        S = c["S"]
        w, k = width(S), len(S)
        r = {0: (k, w, w), **{t: R[p, t, "H2"] for t in BANDS}}
        el = eh = 0
        if k:
            v = c["Z"][2 * w]
            el = isqrt((v - c["radius"]) * SCALE**2 // T)
            eh = isqrt((v + c["radius"]) * SCALE**2 // T) + 1
        d = dict(
            site=site, w=w, k=k, r=r, hard=r[1000][0] > 3, e=(el // NM, -(-eh // NM))
        )
        data[p] = d
        for a, b in zip([0] + BANDS, BANDS):
            assert r[b][0] <= r[a][0] and r[b][1] <= r[a][1]
            assert eh < b * 1000 * NM if r[b][0] == 0 else el >= b * 1000 * NM
        if w < 4:
            continue
        z = P.pop(p)
        m, n, a, b, fine = B.pop(p)
        assert m == w == z["w"] and site == z["site"] and n == len(y) - w + 2
        A, _, l, u = blocks(h, c)
        assert (l, u) == (el, eh)
        lo, hi = lower(A, w - 3, z["directions"]), upper(A, z["weights"])
        assert hi >= lo > 0 and 0 <= a <= b and a * NM <= eh
        # D = E - Q, C = E - E^2/N, G = Q - E^2/N in integer nanometres.
        ql, qu = a * NM, min(eh, b * NM)
        sl, su = el**2 // hi, min(eh, -(-(eh**2) // lo))
        assert sl <= su and sl <= qu

        def diff(x, y):
            assert x[1] >= y[0]
            return max(0, (x[0] - y[1]) // NM), -((y[0] - x[1]) // NM)

        d.update(
            actual=diff((el, eh), (ql, qu)),
            score=diff((el, eh), (sl, su)),
            gap=diff((ql, qu), (sl, su)),
            windows=n,
            fine=fine,
        )
        d["accept"] = {}
        for t in BANDS:
            target = t * 1000 * NM
            gain = r[t][1] < w
            assert eh - ql < target if gain else el - qu >= target
            tag = 1 if eh - sl < target else -1 if el - su >= target else 0
            assert tag != 1 or gain
            if t == 1000:
                assert tag == {"accept": 1, "exclude": -1}[z["result"]]
            d["accept"][t] = tag
    assert not P and not B and len(data) == 1141
    return data


def report(root, folder, out):
    data = join(root, folder)
    X = list(data.values())
    base = [d for d in X if d["w"] >= 4]
    print(
        "windows / refinements",
        sum(d["windows"] for d in base),
        sum(d["fine"] for d in base),
    )
    bands, rates, stats = [], [], []
    for name in ["all"] + SITES:
        G = [d for d in X if name == "all" or d["site"] == name]
        for t in [0] + BANDS:
            V = [d["r"][t] for d in G]
            bands.append(
                dict(
                    group=name,
                    um=t,
                    n=len(G),
                    empty=sum(k == 0 for k, w, j in V),
                    k=sum(k for k, w, j in V),
                    W=sum(w for k, w, j in V),
                    J=sum(j for k, w, j in V),
                    hard=sum(k > 3 for k, w, j in V),
                    conflict=sum(w < j for k, w, j in V),
                    smaller=sum(d["r"][t][0] < d["k"] for d in G),
                    shorter=sum(d["r"][t][1] < d["w"] for d in G),
                    both=sum(
                        d["r"][t][1] < d["w"] and d["r"][t][0] < d["k"] for d in G
                    ),
                )
            )
    save(out, "bands", bands)
    groups = [("all", base)] + [(s, [d for d in base if d["site"] == s]) for s in SITES]
    for group, test in [
        ("one", lambda d: d["w"] == 4),
        ("choice", lambda d: d["w"] > 4),
        ("no_gap", lambda d: d["w"] == d["k"]),
        ("gaps", lambda d: d["w"] > d["k"]),
        ("hard", lambda d: d["hard"]),
        ("easy", lambda d: not d["hard"]),
        ("gain1", lambda d: d["r"][1000][1] < d["w"]),
        ("miss1", lambda d: d["r"][1000][1] < d["w"] and d["accept"][1000] < 0),
    ]:
        groups.append((group, [d for d in base if test(d)]))
    for key in ["k", "w"]:
        for value in sorted({d[key] for d in base}):
            groups.append((key + str(value), [d for d in base if d[key] == value]))
    for name, G in groups:
        if name in ["all", "one", "choice", "hard"] + SITES:
            for t in BANDS:
                good = [d for d in G if d["r"][t][1] < d["w"]]
                rates.append(
                    dict(
                        group=name,
                        um=t,
                        n=len(G),
                        shorter=len(good),
                        empty=sum(d["r"][t][0] == 0 for d in G),
                        accept=sum(d["accept"][t] == 1 for d in G),
                        exclude=sum(d["accept"][t] == -1 for d in G),
                        unresolved=sum(d["accept"][t] == 0 for d in G),
                        missed=sum(d["accept"][t] == -1 for d in good),
                        empty_accept=sum(
                            d["r"][t][0] == 0 and d["accept"][t] == 1 for d in G
                        ),
                    )
                )
        if len(G) < 5:
            continue  # Suppress rare marginal groups.
        for kind in ["actual", "score", "gap"]:
            vals = [d[kind] for d in G]
            row = dict(
                group=name,
                loss=kind,
                n=len(G),
                max_width_nm=max(b - a for a, b in vals),
            )
            for q in [25, 50, 75, 90, 95, 100]:
                j = (q * len(G) - 1) // 100
                for i, tag in enumerate(["lo", "hi"]):
                    row[f"q{q}_{tag}_nm"] = sorted(v[i] for v in vals)[j]
            stats.append(row)
    save(out, "rates", rates)
    save(out, "loss", stats)
    E = defaultdict(dict)
    for p, m, t, l, u, a, b in records(folder, "E"):
        assert p not in E[m, t] and 0 <= l <= u
        lo, hi = data[p]["e"]
        assert a - hi <= 1415 * t and lo - b <= 1415 * t  # radius is 1-Lipschitz
        E[m, t][p] = 1 if u < 10**6 else -1 if l >= 10**6 else 0
    rows = []
    assert len(E) == 9
    for (m, t), V in sorted(E.items()):
        assert V.keys() == data.keys()
        for g in ["all", "hard"] + SITES:
            vals = [
                v
                for p, v in V.items()
                if g == "all"
                or g == data[p]["site"]
                or (g == "hard" and data[p]["hard"])
            ]
            rows.append(
                dict(
                    mode=m,
                    um=t,
                    group=g,
                    n=len(vals),
                    accept=vals.count(1),
                    reject=vals.count(-1),
                    unresolved=vals.count(0),
                )
            )
    save(out, "noise", rows)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required")
    with threadpool_limits(limits=1):
        report(*map(Path, sys.argv[1:]))
