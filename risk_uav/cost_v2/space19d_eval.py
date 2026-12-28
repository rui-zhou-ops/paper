"""Post-lock join only. No thresholds or old answer sets enter solve()."""

import json, sys
from pathlib import Path
from statistics import median
from space19d_bench import sha
from space16_data import paths, read, guard, np, pd
from space19d_algo import METHODS, LEVELS
from space19d_structure import detail, compare, nano
from threadpoolctl import threadpool_limits

LOCK = {
    "support": "d9c078baa34587ca9d4dd68c69276d1fbfb285dff51ae7d1fd20b68be39265ce",
    "essential": "e2586ee748df0d212eedb8508091476aecf779c0c7c425271ed62528241188e0",
    "packets": "1c7d75b83ad92df9be8d272d6f38cdc2632e23a22836a8725ba06ee1a28d85cd",
}
EQUAL = ("zero", "pair", "triple", "extended")
REF = {"D1": "uniform", "D2": "chord", "D5": "dual4", "D6": "opt4"}


def loadrounds(dest, group="timed"):
    path = dest / group
    manifest = json.loads((path / "lock.json").read_bytes())
    allruns = {}
    for r in range(3):
        f = path / f"private_round{r}.jsonl"
        assert sha(f) == manifest["rounds"][str(r)]
        tab = {}
        for line in f.read_bytes().splitlines():
            row = json.loads(line)
            key = row["path"], row["method"]
            assert key not in tab
            tab[key] = row
        assert len(tab) == 1141 * (6 if group == "timed" else 2)
        allruns[r] = tab
    return manifest, allruns


def old(root):
    tables = {}
    for name, key in LOCK.items():
        p = root / "space17" / (name + ".csv")
        assert sha(p) == key
        q = read(p).set_index("path")
        assert q.index.is_unique
        tables[name] = q
    return tables


def precision(y, h, lo, hi, S, sl, su):
    delta = max(0, lo - su), hi - sl
    if any(compare(*delta, t) == -1 for t in LEVELS):
        full = nano(y, h, ())
        cut = (
            nano(y, h, tuple(i for i in range(len(y)) if i not in set(S)))
            if S
            else (0, 0)
        )
        delta = max(delta[0], (full[0] - cut[1]) / 1000), min(
            delta[1], (full[1] - cut[0]) / 1000
        )
    return delta


def capped(m, z, res, y, h, lo, hi):
    if m in REF:
        key = REF[m]
        a, b = int(z[key + "_lo"]), int(z[key + "_hi"])
        if m in ("D1", "D2"):
            l, u, *_ = res["first4"]
            assert a <= hi - l and b >= lo - u
        return a, b, min(4, len(y))
    if m == "D0":
        return 0, 0, len(y)
    S = res["cap"]
    assert len(S) <= 4
    if res["route"] in EQUAL:
        return 0, 0, len(S)
    l, u, *_ = res["first4"]
    a, b = precision(y, h, lo, hi, S, l, u)
    assert 0 <= a <= b
    return a, b, len(S)


def gather(root, dest):
    if not __debug__:
        raise ValueError("Enable assertions")
    guard(dest)
    manifest, runs = loadrounds(dest)
    prior = old(root)
    tab = runs[0]
    records = []
    for p, s, mix, y, h in paths(root):
        y = np.ascontiguousarray(y)
        n = len(y)
        z = prior["support"].loc[p]
        assert z.n == n and z.mixed == mix and z.site == s
        d0 = tab[p, "D0"]["events"]["1000"]
        lo = max(int(z.lo), d0["L"])
        hi = min(int(z.hi), d0["U"])
        assert 0 <= lo <= hi
        for k in (3, 4, 5):
            assert (z[f"opt{k}_lo"] >= 1000) == (z[f"opt{k}_hi"] >= 1000)
        hard = int(z.opt3_lo >= 1000)
        k = (
            4 + int(z.opt4_lo >= 1000) + int(z.opt5_lo >= 1000)
            if hard
            else (0 if z.hi < 1000 else 2)
        )
        route = tab[p, "D4"]["route"]
        exact = route in EQUAL
        assert not (hard and exact)
        need = -1
        if hard:
            a = prior["packets"].loc[p]
            e = prior["essential"].loc[p]
            assert (
                a.site == e.site == s
                and a.kappa == k
                and a.need == e.essential_min == e.essential_max
            )
            need = int(a.need)
        long = int(n > 4 and z.lo >= 1000)
        rec = dict(
            path=p,
            site=s,
            n=n,
            mixed=mix,
            long=long,
            k=k,
            need=need,
            hard=hard,
            exact=int(exact),
            route=route,
            lo=lo,
            hi=hi,
            gap3lo=int(z.opt3_lo),
            gap3hi=int(z.opt3_hi),
            time=sum(h),
            skip=int(any(t >= 150000 for t in h)),
            hmax=max(h, default=0),
            range_m=float(np.max(np.linalg.norm(y - y[0], axis=1))),
            quick=int(
                any(
                    np.linalg.norm(y[i + 1] - y[i]) * 10**6 > 30 * t
                    for i, t in enumerate(h)
                )
            ),
        )
        for method in METHODS + ("D6",):
            obj = tab.get((p, method))
            a, b, num = capped(method, z, obj, y, h, lo, hi)
            rec[method + "gaplo"] = a
            rec[method + "gaphi"] = b
            rec[method + "cap"] = num
            if method == "D6":
                continue
            for t in LEVELS:
                v = obj["events"][str(t)]
                if v["why"] != "unresolved":
                    assert v["U"] < v["L"] + t and v["U"] >= lo and v["L"] <= hi
                    assert len(set(v["S"])) == v["size"] <= v["used"] <= n
                    if t == 1000:
                        assert v["size"] >= k
                if (
                    method in ("D1", "D2", "D3", "D4", "D5")
                    and v["why"] in ("four", "analytic", "active")
                    and v["used"] <= 4
                ):
                    assert a < t
                if t == 1000:
                    for col in ("why", "size", "used", "ext", "full", "sub"):
                        rec[method + col] = v[col]
                    rec[method + "span"] = (
                        max(v["S"]) - min(v["S"]) + 1 if v["S"] else 0
                    )
                    rec[method + "ms"] = (
                        median(
                            runs[r][p, method]["events"]["1000"]["ns"] for r in range(3)
                        )
                        / 1e6
                    )
        records.append(rec)
    d = pd.DataFrame(records)
    assert (len(d), d.n.sum(), d.hard.sum(), d.long.sum()) == (1141, 58946, 113, 963)
    print("precheck", d.route.value_counts().to_dict(), flush=True)
    assert d.exact.sum() == 958
    d.to_csv(dest / "private_cases.csv", index=False, mode="x")
    print("locked join OK", flush=True)


def mechanism(root, dest):
    if not __debug__:
        raise ValueError("Enable assertions")
    guard(dest)
    z = old(root)["support"]
    d = read(dest / "private_cases.csv").set_index("path")
    tab = []
    for p, s, m, y, h in paths(root):
        r = d.loc[p]
        if r.exact:
            continue
        tab.append(
            dict(path=p, **detail(y, h, z.loc[p], int(r.lo), int(r.hi), int(r.k)))
        )
        if len(tab) % 40 == 0:
            print("structure", len(tab), flush=True)
    q = pd.DataFrame(tab)
    assert len(q) == 183
    q.to_csv(dest / "private_mechanisms.csv", index=False, mode="x")
    print(
        "window queries", q.checks.sum(), "unresolved", (q.window < 0).sum(), flush=True
    )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        if sys.argv[3] == "join":
            gather(Path(sys.argv[1]), Path(sys.argv[2]))
        elif sys.argv[3] == "detail":
            mechanism(Path(sys.argv[1]), Path(sys.argv[2]))
        else:
            raise ValueError("Use join or detail")
