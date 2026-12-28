"""Synthetic exhaustive validation and independent paired timings. No solution cache input."""

from space19h_algo import METHODS, solve, search, STEPS, np, width
from space19d_bench import (
    frozen,
    paths,
    guard,
    random,
    Path,
    sys,
    threadpool_limits,
    sha,
    json,
    perf_counter,
)
from itertools import combinations


def synthetic():
    count = 0
    for n in range(2, 5):
        N = tuple(range(n))
        g = [K for s in range(2, n + 1) for K in combinations(N, s)]
        for mask in range(1, 1 << len(g)):
            clauses = [set(K) for i, K in enumerate(g) if (mask >> i) & 1]

            def ok(K):
                return any(s.issubset(K) for s in clauses)

            passing = [K for K in g if ok(K)]
            k = min(map(len, passing))
            opts = [K for K in passing if len(K) == k]
            W = min(map(width, passing))
            J = min(map(width, opts))
            for S in set((passing[0], passing[-1], passing[len(passing) // 2])):
                for tag, proof in [("H1", False), ("H2", False), ("H3", k > 2)]:
                    best, w, route, allsol = search(
                        tag, N, S, ok, lambda: proof, lambda s: None
                    )
                    assert (len(best), w, width(best)) == (k, W, J) and best in opts
                    if tag == "H1":
                        assert sorted(opts) == sorted(allsol)
                    count += 1
    return count


def test():
    t = perf_counter()
    count = synthetic()
    rng = np.random.default_rng(191910)
    cases = 0
    for n in range(1, 10):
        h = list(map(int, rng.integers(30000, 150000, size=n - 1)))
        for scale in (0, 0.04, 2):
            y = rng.normal(size=(n, 2)) * scale
            for v in (1000, 10000, 100000):
                vals = {}
                for m in METHODS:
                    if v != 1000 and m[0] == "G":
                        continue
                    z = solve(m, y, h, v)
                    assert 0 <= z["U"] - z["L"] < v * 1000
                    if m[0] == "H":
                        assert z["complete"]
                        vals[m] = z
                    cases += 1
                for z in vals.values():
                    assert (
                        z["W"] == vals["H1"]["W"]
                        and z["S"] in vals["H1"]["sols"]
                        and width(z["S"]) == width(vals["H1"]["S"])
                    )
    for m in METHODS:
        z = solve(m, np.array([[0.0, 0.0], [0.125, 0.0]]), [4100])
        assert len(z["S"]) == 2
    for n in [4, 8]:
        h = [8000, 8000] + [1000000] * (n - 3)
        t0 = np.cumsum([0] + h)
        y = np.column_stack([30 * t0 / 1e6, np.zeros(n)])
        y[0, 0] -= 0.0033
        y[1, 1] = 0.0033
        y[2, 1] = -0.0033
        y[3:, 0] += 0.0011
        y[-1, 0] += 0.0022
        for m in ("H1", "H2", "H3"):
            z = solve(m, y, h)
            assert z["complete"] and z["W"] == 3 and z["S"] == (0, n - 1)
    return dict(monotone=count, motion=cases, preheat_s=perf_counter() - t)


def sig(z):
    return {k: v for k, v in z.items() if k != "ns" and not k.endswith("_ns")}


def main(root, folder):
    guard(folder)
    assert not list(folder.iterdir())
    lock = test()
    print(lock, flush=True)
    data = frozen(paths(root))
    assert len(data) == 1141 and sum(len(y) for p, y, h in data) == 58946
    random.Random(191910).shuffle(data)
    hist = {}
    lock["files"] = {}
    for r in range(4):
        start = perf_counter()
        f = folder / f"private_{r}.jsonl"
        with f.open("x", encoding="utf8") as stream:
            for i, (p, y, h) in enumerate(data):
                k = (i + r) % len(METHODS)
                for t in [1000] if r < 3 else [10000, 100000]:
                    for m in METHODS[k:] + METHODS[:k] if r < 3 else ("H2", "H3"):
                        z = solve(m, y, h, t)
                        if not r:
                            hist[p, m] = sig(z)
                        elif r < 3:
                            assert sig(z) == hist[p, m]
                        stream.write(
                            json.dumps(
                                dict(path=p, tol=t, m=m, z=z), separators=(",", ":")
                            )
                            + "\n"
                        )
                if (i + 1) % 300 == 0:
                    print(r, i + 1, round(perf_counter() - start, 2), flush=True)
        lock["files"][r] = sha(f)
        print("done", r, perf_counter() - start, flush=True)
    file = folder / "lock.json"
    file.write_text(json.dumps(lock, indent=2))
    print(sha(file))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        if len(sys.argv) == 1:
            print(test())
        else:
            main(*map(Path, sys.argv[1:]))
