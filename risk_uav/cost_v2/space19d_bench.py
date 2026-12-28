"""Single-process timed driver. Writes private receipts only outside the repository."""

import sys, json, platform, hashlib, random
from pathlib import Path
from time import perf_counter, perf_counter_ns
from space19d_algo import METHODS, LEVELS, np, solve, proposal
from space16_data import paths, guard
from threadpoolctl import threadpool_limits
from space16_triples import bound
import space16_triples as tri


def frozen(records):
    return [(p, np.ascontiguousarray(y, dtype=float), h) for p, _, _, y, h in records]


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def warm():
    tri.D = 10**6
    y = np.array([[i, (-1.0) ** i] for i in range(9)])
    start = perf_counter_ns()
    proposal(y, [100000] * 8)
    cold = perf_counter_ns() - start
    count = 0
    for y, h in [
        (y, [100000] * 8),
        (np.zeros((1, 2)), []),
        (np.zeros((6, 2)), [50000] * 5),
        (
            np.array([[1.0, 3], [0, 0], [3, 2.1], [14, 5], [20, 3], [32, 2]]),
            [70000, 100000, 110000, 200000, 30000],
        ),
        (np.array([[0.0, 0], [8.0, 0]]), [100000]),
    ]:
        for m in METHODS:
            out = solve(m, y, h)
            for t, v in out["events"].items():
                assert 0 <= v["L"] <= v["U"] < v["L"] + t
                if v["S"]:
                    ll, uu, *_ = bound(y, h, v["S"])
                    assert v["L"] <= uu and ll <= v["U"]
                else:
                    assert v["L"] == 0
                count += 1
    return cold, count


def bench(root, out):
    if not __debug__:
        raise ValueError("Enable assertions")
    guard(out)
    if list(out.iterdir()):
        raise ValueError("Fresh directory required")
    cold, tests = warm()
    print("warm/test ns, cases", cold, tests, flush=True)
    data = frozen(paths(root))
    assert len(data) == 1141 and sum(len(y) for p, y, h in data) == 58946
    random.Random(191904).shuffle(data)
    manifest = {
        "cold": cold,
        "synthetic": tests,
        "python": platform.python_version(),
        "timers": {},
        "rounds": {},
    }
    hist = {}
    for rep in range(3):
        block = perf_counter()
        dest = out / f"private_round{rep}.jsonl"
        with dest.open("x", encoding="utf8") as w:
            for i, (p, y, h) in enumerate(data):
                k = (i + 2 * rep) % 6
                for method in METHODS[k:] + METHODS[:k]:
                    res = solve(method, y, h)
                    w.write(
                        json.dumps(
                            dict(path=p, method=method, n=len(y), **res),
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                    sig = [
                        tuple((k, v) for k, v in e.items() if k != "ns")
                        for e in res["events"].values()
                    ]
                    if rep == 0:
                        hist[p, method] = sig
                    else:
                        assert hist[p, method] == sig
                if i % 200 == 199:
                    print(
                        "round",
                        rep + 1,
                        i + 1,
                        "elapsed",
                        round(perf_counter() - block, 2),
                        flush=True,
                    )
        manifest["timers"][rep] = perf_counter() - block
        manifest["rounds"][rep] = sha(dest)
        print("completed", rep + 1, manifest["timers"][rep], flush=True)
    (out / "lock.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print("outputs locked", sha(out / "lock.json"))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        bench(Path(sys.argv[1]), Path(sys.argv[2]))
