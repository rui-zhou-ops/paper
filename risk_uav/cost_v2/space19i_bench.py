"""Preregistered matched-delivery run and synthetic checks, without any history."""

from space19h_bench import (
    random,
    sha,
    json,
    sys,
    Path,
    frozen,
    paths,
    guard,
    perf_counter,
    sig,
    threadpool_limits,
)
from space19i_algo import METHODS, solve, hsolve, np, width


def test():
    start = perf_counter()
    rng = np.random.default_rng(191921)
    total = 0
    branches = {}

    def check(y, h):
        nonlocal total
        q = hsolve("H1", y, h)
        for m in METHODS:
            z = solve(m, y, h)
            assert 0 <= z["U"] - z["L"] < 10**6
            if m != "G4":
                assert (
                    z["complete"]
                    and z["S"] in q["sols"]
                    and width(z["S"]) == width(q["S"])
                    and q["W"] == z["W"]
                )
            for k in ["direct", "miss", "reuse", "inherited", "skip"]:
                branches[k] = branches.get(k, 0) + z.get(k, 0)
            total += 1

    for n in [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14]:
        for scale in (0, 0.025, 0.1, 0.5, 8):
            h = list(map(int, rng.integers(40000, 150000, size=n - 1)))
            y = rng.normal(size=(n, 2)) * scale
            check(y, h)
    for n in (4, 5, 6, 7, 8, 9, 10):
        e = np.asarray([(1, 0), (0, 1), (-1, 0), (0, -1)] * n, dtype=float)[:n]
        b = e.copy()
        b[0] = b[-1] = 0
        g = -2 * b
        g[1:] += b[:-1]
        g[:-1] += b[1:]
        check(
            -0.04 * e + 0.02 * g / np.linalg.norm(g, axis=1)[:, None],
            [100000] * (n - 1),
        )
    for n in [4, 8]:
        h = [8000, 8000] + [1000000] * (n - 3)
        y = np.column_stack([30 * np.cumsum([0] + h) / 1e6, np.zeros(n)])
        y[0, 0] -= 0.0033
        y[1, 1] = 0.0033
        y[2, 1] = -0.0033
        y[3:, 0] += 0.0011
        y[-1, 0] += 0.0022
        check(y, h)
    check(np.array([[0.0, 0.0], [0.125, 0.0]]), [4100])
    return dict(count=total, branches=branches, preheat=perf_counter() - start)


def run(root, folder, methods=METHODS, algo=solve, seed=191921, warm=test):
    guard(folder)
    assert not list(folder.iterdir())
    lock = warm()
    print(lock, flush=True)
    data = frozen(paths(root))
    random.Random(seed).shuffle(data)
    assert len(data) == 1141 and sum(len(y) for p, y, h in data) == 58946
    cache = {}
    lock["files"] = []
    for r in range(3):
        f = folder / f"private_{r}.jsonl"
        with f.open("x", encoding="utf8") as out:
            for i, (p, y, h) in enumerate(data):
                j = (i + r) % len(methods)
                for m in methods[j:] + methods[:j]:
                    z = algo(m, y, h)
                    if r == 0:
                        cache[p, m] = sig(z)
                    else:
                        assert cache[p, m] == sig(z)
                    out.write(
                        json.dumps(dict(path=p, m=m, z=z), separators=(",", ":")) + "\n"
                    )
        lock["files"].append(sha(f))
        print(r, flush=True)
    f = folder / "lock.json"
    f.write_text(json.dumps(lock, indent=2))
    print(sha(f))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        if len(sys.argv) == 1:
            print(test())
        else:
            run(*map(Path, sys.argv[1:]))
