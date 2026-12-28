"""19G. Single-thread paired benchmark. Local-only receipts."""

from space19g_algo import run, METHODS, columns, sp, np, US
from space19d_bench import (
    sha,
    guard,
    paths,
    frozen,
    threadpool_limits,
    random,
    json,
    Path,
    sys,
    perf_counter,
    warm,
    bound,
)
from space16_data import stencils
from itertools import combinations


def test():
    start = perf_counter()
    warm()
    rng = np.random.default_rng(191908)
    ntests = cases = 0
    for n in range(1, 9):
        h = list(map(int, rng.integers(70000, 160000, size=n - 1)))
        y = rng.normal(size=(n, 2)) * 2
        if n > 1:
            B, r = stencils(np.array(h) / US, 30, 8)
            for k in range(2, n + 1):
                for S in combinations(range(n), k):
                    a, i, p, b, c = columns(
                        y, np.array(h) / US, np.array(S, dtype=np.int64)
                    )
                    M = sp.csc_matrix((a, i, p), shape=(len(b), len(c)))
                    ref = sp.kron(
                        -sp.vstack([sp.eye(n, format="csr")[list(S)], B]), sp.eye(2)
                    ).toarray()
                    assert np.array_equal(
                        M.toarray()
                        .reshape(-1, 3, len(c))[:, 1:, :-1]
                        .reshape(-1, 2 * n),
                        ref,
                    )
                    d = M.toarray().reshape(-1, 3, len(c))[:, 0, :]
                    expected = np.zeros_like(d)
                    expected[:k, -1] = -1
                    assert (
                        np.array_equal(d, expected)
                        and np.count_nonzero(c) == 1
                        and c[-1] == 1
                    )
                    assert np.array_equal(b[3 * k :: 3], r)
                    assert np.array_equal(b.reshape(-1, 3)[:k, 1:], y[0] - y[list(S)])
                    ntests += 1
        for y1 in (y, y * 0, np.ascontiguousarray(y * 0.13)):
            ll, uu, *_ = bound(y1, h, tuple(range(n)))
            for m in METHODS:
                e = run(m, y1, h)["events"]
                for t, z in e.items():
                    assert (
                        0 <= z["L"] <= z["U"] < z["L"] + t
                        and z["U"] >= ll
                        and z["L"] <= uu
                    )
                    assert z["L"] <= (bound(y1, h, z["S"])[1] if z["S"] else 0)
                    cases += 1
    for tag in METHODS:
        assert (
            run(tag, np.array([[0.0, 0.0], [0.125, 0.0]]), [4100])["events"][1000][
                "size"
            ]
            == 2
        )
    return dict(matrix=ntests, events=cases, warm_s=perf_counter() - start)


def main(root, out):
    guard(out)
    if list(out.iterdir()):
        raise ValueError("Fresh folder required")
    lock = test()
    print(lock, flush=True)
    records = frozen(paths(root))
    assert len(records) == 1141 and sum(len(y) for p, y, h in records) == 58946
    random.Random(191908).shuffle(records)
    hist = {}
    lock.update(rounds={}, elapsed={})
    for r in range(3):
        t = perf_counter()
        file = out / f"private_round{r}.jsonl"
        with file.open("x", encoding="utf8") as f:
            for i, (p, y, h) in enumerate(records):
                j = (i + 3 * r) % len(METHODS)
                for m in METHODS[j:] + METHODS[:j]:
                    z = run(m, y, h)["events"]
                    sig = {
                        t: {k: v for k, v in e.items() if k != "ns"}
                        for t, e in z.items()
                    }
                    if r:
                        assert sig == hist[p, m]
                    else:
                        hist[p, m] = sig
                    f.write(
                        json.dumps(
                            dict(path=p, method=m, n=len(y), events=z),
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                if (i + 1) % 300 == 0:
                    print(r + 1, i + 1, round(perf_counter() - t, 3), flush=True)
        lock["rounds"][r] = sha(file)
        lock["elapsed"][r] = perf_counter() - t
        print("complete", r, lock["elapsed"][r], flush=True)
    f = out / "lock.json"
    f.write_text(json.dumps(lock, indent=2))
    print(sha(f))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        if len(sys.argv) == 1:
            print(test())
        else:
            main(*map(Path, sys.argv[1:]))
