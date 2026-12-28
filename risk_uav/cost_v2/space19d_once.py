"""Separate post-hoc paired benchmark. One full fit, no second optimization."""

from space19d_algo import now, IntegerProof, attempt, sq, solve, LEVELS
from space19d_bench import (
    frozen,
    sha,
    paths,
    guard,
    threadpool_limits,
    json,
    Path,
    sys,
    random,
    np,
)


def once(y, h):
    start = now()
    n = len(y)
    allpos = tuple(range(n))
    P = IntegerProof(y, h)
    counts = dict(full=0, sub=0, ext=0, bad=0, attempt=0)
    z = attempt(P, y, allpos, counts)
    events = {}
    if z:
        l, u, U, d, rows, w = z
        order = sorted(allpos, key=lambda i: (-sq(rows[2][i]), i)) if rows else allpos
        for k in [0, *range(2, n + 1)]:
            S = tuple(sorted(order[:k]))
            L = l if k == n else P.lower(rows, S)
            assert 0 <= L <= U
            for t in LEVELS:
                if t not in events and U - L < t:
                    events[t] = dict(
                        S=S,
                        L=L,
                        U=U,
                        size=k,
                        used=n,
                        why="prefix",
                        **counts,
                        ns=now() - start,
                    )
            if 1000 in events:
                break
    end = now() - start
    for t in LEVELS:
        if t not in events:
            events[t] = dict(
                S=[], L=-1, U=-1, size=n, used=n, why="unresolved", **counts, ns=end
            )
    events[1000]["ns"] = end
    return dict(events=events)


def run(root, out):
    if not __debug__:
        raise ValueError("Enable assertions")
    guard(out)
    if list(out.iterdir()):
        raise ValueError("Fresh directory required")
    y = np.array([[i, (-1.0) ** i] for i in range(9)])
    for m in ("D0", "D7"):
        r = solve(m, y, [100000] * 8) if m == "D0" else once(y, [100000] * 8)
        assert all(e["why"] != "unresolved" for e in r["events"].values())
    data = frozen(paths(root))
    assert len(data) == 1141 and sum(len(y) for p, y, h in data) == 58946
    random.Random(191904).shuffle(data)
    hashes = {}
    hist = {}
    for rep in range(3):
        f = out / f"private_round{rep}.jsonl"
        with f.open("x", encoding="utf8") as writer:
            for i, (p, y, h) in enumerate(data):
                for m in ("D0", "D7") if (i + rep) % 2 == 0 else ("D7", "D0"):
                    z = solve(m, y, h) if m == "D0" else once(y, h)
                    sig = [
                        {k: v for k, v in e.items() if k != "ns"}
                        for e in z["events"].values()
                    ]
                    if rep:
                        assert hist[p, m] == sig
                    else:
                        hist[p, m] = sig
                    writer.write(
                        json.dumps(
                            dict(path=p, n=len(y), method=m, **z), separators=(",", ":")
                        )
                        + "\n"
                    )
        hashes[rep] = sha(f)
        print("completed", rep + 1, flush=True)
    lock = out / "lock.json"
    lock.write_text(json.dumps(dict(rounds=hashes), indent=2), encoding="utf8")
    print("locked", sha(lock), flush=True)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run(Path(sys.argv[1]), Path(sys.argv[2]))
