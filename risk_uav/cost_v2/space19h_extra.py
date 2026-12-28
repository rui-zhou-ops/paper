"""Post-lock matched-delivery comparison only. H4 discards unnecessary dual work."""

from space19h_bench import (
    frozen,
    paths,
    guard,
    random,
    Path,
    sys,
    threadpool_limits,
    sha,
    json,
    test,
    sig,
)
from space19h_algo import solve, IntegerProof, fitted, STEPS


class Capture:
    def __init__(self, P):
        self.h = P.h
        self.P = P
        self.radius = P.radius

    def upper(self, q):
        self.d = self.P.upper(q)
        return self.d


def lazy(P, y, h, K, cap, z):
    i, j = K[0], K[-1] + 1
    Y = y[i:j]
    if i or j < len(y):
        P = IntegerProof(Y, h[i : j - 1])
    probe = Capture(P)
    S = tuple(u - i for u in K)
    g = fitted(probe, Y, S, True)
    if g is None:
        return None
    u = P.radius(max(probe.d[t] for t in S))
    if u * 1000 <= cap or g[3] is None:
        z["saved"] = z.get("saved", 0) + 1
        return 0, u
    return P.lower(P.rows(g[3]), S), u


def run(root, dest):
    guard(dest)
    assert not list(dest.iterdir())
    test()
    data = frozen(paths(root))
    random.Random(191911).shuffle(data)
    cache = {}
    lock = {}
    for r in range(3):
        file = dest / f"private_{r}.jsonl"
        with file.open("x") as out:
            for i, (p, y, h) in enumerate(data):
                for m in ("H2", "H4") if (i + r) % 2 else ("H4", "H2"):
                    z = solve("H2", y, h, lazy=lazy if m == "H4" else None)
                    if not r:
                        cache[p, m] = sig(z)
                    else:
                        assert cache[p, m] == sig(z)
                    out.write(json.dumps(dict(path=p, m=m, z=z)) + "\n")
        lock[r] = sha(file)
        print(r, flush=True)
    f = dest / "lock.json"
    f.write_text(json.dumps(lock))
    print(sha(f))


def audit(root, dest, out):
    from space19h_eval import (
        load,
        historical,
        groups,
        time_stats,
        publish,
        np,
        history,
        width,
    )

    lock = json.loads((dest / "lock.json").read_bytes())
    runs = []
    for r in range(3):
        f = dest / f"private_{r}.jsonl"
        assert sha(f) == lock[str(r)]
        runs.append(
            {
                (a["path"], a["m"]): a["z"]
                for a in map(json.loads, f.read_bytes().splitlines())
            }
        )
        assert len(runs[-1]) == 2282
    d, _ = historical(root, root / "space19f")
    sol = history(root / "space19f/extra")[0]
    _, main = load(dest.parent)
    for p in d.index:
        b = sol[p, "F3"]
        ref = main[0][p, 1000, "H2"]
        assert sig(runs[0][p, "H2"]) == sig(ref)
        for m in ("H2", "H4"):
            z = runs[0][p, m]
            assert (
                z["complete"]
                and z["S"] in b["sols"]
                and width(z["S"]) == z["W"] == b["W"]
            )
            assert 0 <= z["U"] - z["L"] < 10**6
    rows = []
    for name, x in groups(d):

        def ns(m, field="ns"):
            return np.array([[a[p, m].get(field, 0) for p in x.index] for a in runs])

        for m in ("H2", "H4"):
            rows.append(
                dict(
                    group=name,
                    n=len(x),
                    method=m,
                    same=sum(
                        runs[0][p, m]["S"] == runs[0][p, "H2"]["S"] for p in x.index
                    ),
                    same_bounds=sum(
                        all(runs[0][p, m][f] == runs[0][p, "H2"][f] for f in ["L", "U"])
                        for p in x.index
                    ),
                    **{
                        f: ns(m, f)[0].sum()
                        for f in [
                            "complete",
                            "cones",
                            "pairs",
                            "fine",
                            "calls",
                            "saved",
                        ]
                    },
                    **{
                        s + "_s": np.median(ns(m, s + "_ns").sum(axis=1)) / 1e9
                        for s in STEPS
                    },
                    **time_stats(ns(m), ns("H2")),
                )
            )
    publish(rows, out, "extra")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        (run if len(sys.argv) == 3 else audit)(*map(Path, sys.argv[1:]))
