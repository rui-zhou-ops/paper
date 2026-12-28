"""19F paired benchmark. Only synthetic checks and frozen development inputs."""

from space19f_algo import run, METHODS, refine, key
from space19e_algo import (
    LEVELS,
    np,
    moment,
    closed,
    IntegerProof,
    attempt,
)
from space19d_bench import (
    warm,
    paths,
    frozen,
    guard,
    random,
    sha,
    perf_counter,
    Path,
    sys,
    threadpool_limits,
    json,
    bound,
)
from itertools import combinations


def test():
    cold, checks = warm()
    count = 0
    probes = 0
    for y, h in [
        ([[1, 1]], []),
        ([[0, 0], [0.125, 0]], [4100]),
        ([[0, 0], [1, 0], [0, 0], [0.9, 0]], [100000] * 3),
        (
            [[0, 0], [0.3, 0], [4, 3], [1, 1], [3, 2], [4, 2]],
            [100003, 71009, 131101, 170001, 190003],
        ),
        ([[0, 0], [0, 1], [3, 6], [18, 0], [5, 3]], [80000, 93171, 160003, 99997]),
        ([[i, (-1) ** i] for i in range(7)], [100000] * 6),
        (
            [[1, 0], [1, 2], [6, 0], [18, 2], [12, 1], [14, 0]],
            [70001, 89005, 130107, 111113, 111119],
        ),
        ([[0, 0], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0]], [200000] * 5),
    ]:
        y = np.array(y, dtype=float)
        full = tuple(range(len(y)))
        l, u, *_ = bound(y, h, full)
        P = IntegerProof(y, h)
        z = attempt(P, y, full, dict(attempt=0, full=0, sub=0, bad=0))
        for k in range(2, len(y)):
            if z[4] is None:
                continue
            for S in combinations(full, k):
                L = moment(P, z[4], S)
                assert max(L, closed(P, S)) <= bound(y, h, S)[1]
                probes += 1
        for m in METHODS:
            r = run(m, y, h)
            for t, e in r["events"].items():
                assert (
                    0 <= e["L"] <= e["U"] < e["L"] + t and e["U"] >= l and e["L"] <= u
                )
                assert e["L"] <= (bound(y, h, e["S"])[1] if e["S"] else 0)
                count += 1
        if len(y) == 2:
            assert len(r["events"][1000]["S"]) == 2
    # Synthetic A2-style nonminimal seed; one long pair and a disjoint local triple.
    for M in (4, 8, 15):
        y = np.zeros((M + 6, 2))
        for i in range(len(y)):
            y[i, 0] = 3 * i - 0.04 * max(0, i - M) * max(0, i - M - 1)
        y[[0, M, -3, -2, -1], 0] += [-0.1, 0.1, -0.1, 0.1, -0.1]
        h = [100000] * (M + 5)
        seed = dict(L=99999, U=100001, S=(0, M, M + 1), why="test")
        e = refine(y, h, 1000, seed, False)
        assert e["S"] == (0, M)
        seed["S"] = (0, M + 3, M + 4, M + 5)
        a = refine(y, h, 1000, seed, True)
        assert len(a["S"]) == 3
        seed["S"] = (0, M + 1, M + 3, M + 4, M + 5)
        assert refine(y, h, 1000, seed, True)["S"] == (M + 3, M + 4, M + 5)
    # A valid pair whose earlier member can be exchanged for a closer one.
    seed = dict(L=99999, U=100001, S=(0, 2), why="test")
    v = refine(
        np.array([[-0.1, 0], [2.9, 0], [6.1, 0]]), [100000] * 2, 1000, seed, True
    )
    assert v["S"] == (1, 2) and v["swaps"] == 1
    return dict(cold_ns=cold, old_tests=checks, new_events=count, lower_probes=probes)


def bench(root, out):
    if not __debug__:
        raise ValueError("Enable assertions")
    guard(out)
    if list(out.iterdir()):
        raise ValueError("Fresh directory required")
    manifest = test()
    print(manifest, flush=True)
    data = frozen(paths(root))
    assert len(data) == 1141 and sum(len(y) for p, y, h in data) == 58946
    random.Random(191906).shuffle(data)
    hist = {}
    manifest.update(rounds={}, elapsed={})
    for r in range(3):
        start = perf_counter()
        f = out / f"private_round{r}.jsonl"
        with f.open("x", encoding="utf8") as w:
            for i, (p, y, h) in enumerate(data):
                j = (i + 3 * r) % len(METHODS)
                for m in METHODS[j:] + METHODS[:j]:
                    z = run(m, y, h)
                    sig = [
                        {k: v for k, v in e.items() if k != "ns"}
                        for e in z["events"].values()
                    ]
                    if r:
                        assert sig == hist[p, m]
                    else:
                        hist[p, m] = sig
                    w.write(
                        json.dumps(
                            dict(path=p, method=m, n=len(y), **z), separators=(",", ":")
                        )
                        + "\n"
                    )
                if i % 300 == 299:
                    print(r + 1, i + 1, round(perf_counter() - start, 2), flush=True)
        manifest["rounds"][r] = sha(f)
        manifest["elapsed"][r] = perf_counter() - start
        print("completed", r + 1, manifest["elapsed"][r], flush=True)
    lock = out / "lock.json"
    lock.write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print("locked", sha(lock), flush=True)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        if len(sys.argv) == 1:
            print(test())
        else:
            bench(Path(sys.argv[1]), Path(sys.argv[2]))
