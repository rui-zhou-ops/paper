"""Locked secondary-radius dual bound and separate B3 comparison. No selector feedback."""

from space19e_eval import (
    readruns,
    paths,
    cases,
    groups,
    time_stats,
    guard,
    Path,
    sys,
    threadpool_limits,
    pd,
    np,
    json,
    sha,
    LEVELS,
)
from space19e_relax import propose, IntegerProof, US
from space19d_algo import sq
from math import isqrt
from time import perf_counter


def conditional(P, S, cap, w):
    if not np.isfinite(w).all():
        return 0
    a, b, g = P.rows(w)

    def up(z):
        t = sq(z)
        i = isqrt(t)
        return i + (i * i < t)

    h = P.h
    cost = 30 * US * sum(t * up(z) for t, z in zip(h, a)) + 4 * sum(
        l * r * (l + r) * up(z) for l, r, z in zip(h, h[1:], b)
    )
    dot = abs(sum(x * u + y * v for (x, y), (u, v) in zip(g, P.y)))
    inside = sum(up(g[i]) for i in S)
    outside = sum(up(v) for i, v in enumerate(g) if i not in S)
    N = dot * US**2 - (cost + inside * cap * US) * P.D
    if not outside:
        assert N <= 0
        return 0
    return max(0, N // (outside * P.D * US))


def load(folder, nmethods=3):
    lock = json.loads((folder / "lock.json").read_bytes())
    tables = []
    for i in range(3):
        f = folder / f"private_round{i}.jsonl"
        assert sha(f) == lock[str(i)]
        t = {}
        for line in f.read_bytes().splitlines():
            r = json.loads(line)
            k = r["path"], r["method"]
            assert k not in t
            t[k] = r
        assert len(t) == 1141 * nmethods
        tables.append(t)
    return tables


def main(root, dest, out):
    guard(dest)
    d = cases(root, root / "space19d")
    prior = readruns(dest)[0]
    runs = load(dest / "extra")
    tab = runs[0]
    methods = ["D0", "B1", "B3", "B4"]
    batch = load(dest / "margin", 4)
    rows = []
    elapsed = 0.0
    for p, site, mix, y, h in paths(root):
        r = d.loc[p]

        def sig(src, m, t):
            return {k: v for k, v in src[p, m]["events"][t].items() if k != "ns"}

        for t in map(str, LEVELS):
            for m in methods[:2]:
                assert sig(prior, m, t) == sig(tab, m, t)
            for m in methods[:3]:
                assert sig(batch[0], m, t) == sig(tab, m, t)
            for src, m in [(tab, "B3"), (batch[0], "B4")]:
                e = src[p, m]["events"][t]
                assert (
                    0 <= e["L"] <= e["U"] < e["L"] + int(t)
                    and e["U"] >= r.lo
                    and e["L"] <= r.hi
                )
                assert e["S"] == tab[p, "B1"]["events"][t]["S"]
        trial = prior[p, "B1"]["trials"]
        status = tab[p, "B3"]["status"]
        if not trial:
            assert status == "none"
            continue
        ((l, u, first, sec),) = trial
        assert (sec is not None) == (status == "locked")
        S = prior[p, "D2"]["cap"]
        P = IntegerProof(y, h)
        w = propose(P, y, S, u + 1, audit=True)
        L = conditional(P, S, u + 1, w)
        assert L <= first and (sec is None or L <= sec)
        good = r.D2gaphi < 1000
        assert good or r.D2gaplo >= 1000
        why = tab[p, "B3"]["events"]["1000"]["why"]
        reach = sec is not None and sec - l < 1000
        impossible = L - u >= 1000
        assert not (reach and impossible)
        assert not reach or good
        recovered = False
        if not reach and not impossible:
            start = perf_counter()
            bound, flag = propose(P, y, S, u + 1, interior=True)
            recovered = flag == "locked" and bound - l < 1000
            elapsed += perf_counter() - start
            assert flag != "locked" or L <= bound
            assert not recovered or good
        ev = batch[0][p, "B4"]["events"]["1000"]
        hit = ev["why"] == "secondary"
        assert not hit or (not impossible and good and L <= ev["U"])
        rows.append(
            dict(
                path=p,
                margin_pass=int(hit),
                margin_last=int(hit and not reach and not impossible and not recovered),
                final_unknown=int(not (hit or reach or impossible or recovered)),
                good=int(good),
                over=int(status == "over"),
                motion=int(status == "motion"),
                nonfinite=int(status == "nonfinite"),
                locked=int(status == "locked"),
                unlocked_pass=int(why == "unlocked"),
                proved=int(reach),
                impossible=int(impossible),
                unknown=int(not reach and not impossible),
                midpoint_proved=int(recovered),
                remaining=int(not reach and not impossible and not recovered),
                unlocked_blocked=int(why == "unlocked" and impossible),
                blocked_on_good=int(good and impossible),
                no_locked_cert=int(L - l >= 1000),
            )
        )
    z = pd.DataFrame(rows).set_index("path")
    assert len(z) == 889
    cond = []
    timings = []
    previous = []
    for g, x in groups(d):
        q = z.loc[z.index.intersection(x.index)]
        cond.append(dict(group=g, count=len(x), tried=len(q), **q.sum().to_dict()))
        for batch_runs, labels, output in [
            (runs, methods[:3], previous),
            (batch, methods, timings),
        ]:
            for t in sorted(LEVELS):

                def times(m):
                    return np.array(
                        [
                            [run[p, m]["events"][str(t)]["ns"] for p in x.index]
                            for run in batch_runs
                        ]
                    )

                for m in labels:
                    events = [batch_runs[0][p, m]["events"][str(t)] for p in x.index]
                    output.append(
                        dict(
                            group=g,
                            tol_um=t,
                            method=m,
                            count=len(events),
                            size_sum=sum(e["size"] for e in events),
                            width_max=max(e["U"] - e["L"] for e in events),
                            **{
                                k: sum(e["why"] == k for e in events)
                                for k in (
                                    "first",
                                    "secondary",
                                    "unlocked",
                                    "bridge",
                                    "fallback",
                                )
                            },
                            full=sum(e["full"] for e in events),
                            **time_stats(times(m), times("D0")),
                        )
                    )
    for name, values in [
        ("conditional", cond),
        ("extra", previous),
        ("margin", timings),
    ]:
        pd.DataFrame(values).to_csv(
            out / (name + ".csv"),
            index=False,
            lineterminator="\n",
            float_format="%.12g",
        )
    print(cond[0], "midpoint seconds", elapsed)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
