"""Public discrete tests. No SPD inputs. Only the adjacent conflict subsystem is timed."""

from space15_kernel import schedule, peaks, zero
import sys
import random, statistics, time, csv, io
from itertools import combinations
from pathlib import Path

P = Path(__file__).resolve().parent / "results/space15"


def test():
    from space14_check import brute

    rng = random.Random(1515)
    for n in range(2, 9):
        c = min(n - 1, 3)
        for _ in range(20):
            E = [
                e
                for r in (2, 3)
                for e in combinations(range(n), r)
                if rng.random() < 0.17
            ]
            r = brute(n, E, c)
            assert next((j for j, x in enumerate(r) if not x), c + 1) == min(
                c + 1, zero(E)
            )
            for m, ends in [
                (m, ends)
                for m in ("prefix", "interval")
                for ends in (None, peaks(n, E))
            ]:
                plans = schedule(n, E, c, m, ends=ends)
                assert r == [v[0] for v in plans]
                for k, (b, parts) in enumerate(plans):
                    assert (
                        len(parts) <= k + 1 and parts[0][0] == 0 and parts[-1][1] == n
                    )
                    assert all(a[1] == q[0] for a, q in zip(parts, parts[1:]))
                    assert b == sum(len(z) for i, j, z in parts)
                    for i, j, z in parts:
                        assert i < j and all(i <= v < j for v in z)
                        assert all(
                            set(e) & set(z) for e in E if i <= e[0] and e[-1] < j
                        )


def compress(E):
    V = sorted(set(i for e in E for i in e))
    mp = {v: i for i, v in enumerate(V)}
    return max(1, len(V)), [tuple(mp[v] for v in e) for e in E]


def run():
    rows = []
    for n in (32, 64, 128, 256, 512):
        for kind, q in [("fixed", 2), ("sparse", n // 16), ("dense", n // 4)]:
            # t=i, y=54 for isolated spikes and 0 elsewhere. Each spike forces two
            # adjacent cuts. Constant zero on an uncut tail and isolated spikes attain the bound.
            E = [
                (j, j + 1)
                for i in range(q)
                for j in (1 + i * (n // q), 2 + i * (n // q))
            ]
            c = min(8, q * 2)
            for shrink in (0, 1):
                a, e = compress(E) if shrink else (n, E)
                costs = {"prefix": [], "interval": []}
                stat = {}
                for rep in range(6):
                    for method in (
                        ["prefix", "interval"] if rep % 2 else ["interval", "prefix"]
                    ):
                        z = {}
                        begin = time.perf_counter()
                        w = schedule(a, e, c, method, z)
                        elapsed = time.perf_counter() - begin
                        assert [p[0] for p in w] == [q - k // 2 for k in range(c + 1)]
                        if rep:
                            costs[method].append(elapsed)
                        stat[method] = z
                for method in costs:
                    rows.append(
                        dict(
                            n=n,
                            profile=kind,
                            spikes=q,
                            cuts=c,
                            compressed=shrink,
                            vertices=a,
                            method=method,
                            ms=round(1000 * statistics.median(costs[method]), 6),
                            **stat[method]
                        )
                    )
                print(
                    n,
                    kind,
                    shrink,
                    [round(1000 * statistics.median(v), 3) for v in costs.values()],
                    flush=True,
                )
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else P / "stress.csv"
    dest.parent.mkdir(exist_ok=True, parents=True)
    with dest.open("x", encoding="utf8", newline="") as f:
        f.write(s.getvalue())


if __name__ == "__main__":
    test()
    run()
