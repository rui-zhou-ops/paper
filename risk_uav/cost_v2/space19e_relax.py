"""Separate post-hoc batch. Same secondary proposal, different acceptance of unlocked candidates."""

from space19e_algo import (
    np,
    cb,
    sp,
    stencils,
    norm,
    US,
    LEVELS,
    run,
    now,
    IntegerProof,
    simple,
    attempt,
)
from space19d_bench import (
    random,
    frozen,
    paths,
    threadpool_limits,
    json,
    sha,
    guard,
    Path,
    sys,
)


def propose(P, y, S, cap, audit=False, interior=False):
    # Fixed selected radii. Minimize the maximum distance at the complement.
    n = len(y)
    B, r = stencils(np.array(P.h) / US, 30, 8)
    missing = np.array(sorted(set(range(n)) - set(S)), dtype=int)
    assert len(missing)
    K = sp.kron(-sp.vstack([sp.eye(n), B]), sp.eye(2), format="coo")
    mat = sp.csc_matrix(
        (
            np.r_[-np.ones(len(missing)), K.data],
            (
                np.r_[missing * 3, K.row // 2 * 3 + 1 + K.row % 2],
                np.r_[np.full(len(missing), 2 * n), K.col],
            ),
        ),
        shape=(3 * (n + len(r)), 2 * n + 1),
    )
    radii = np.zeros(n)
    radii[list(S)] = (cap - 0.5 if interior else cap) / US
    rhs = np.column_stack(
        [np.r_[radii, r], np.vstack([y[0] - y, np.zeros((len(r), 2))])]
    ).ravel()
    opt = cb.DefaultSettings()
    opt.verbose = False
    opt.max_threads = 1
    opt.tol_feas = opt.tol_gap_abs = opt.tol_gap_rel = 1e-10
    z = cb.DefaultSolver(
        sp.csc_matrix((2 * n + 1, 2 * n + 1)),
        np.r_[np.zeros(2 * n), 1.0],
        mat,
        rhs,
        [cb.SecondOrderConeT(3)] * (n + len(r)),
        opt,
    ).solve()
    x = np.asarray(z.x[:-1]).reshape(n, 2)
    if audit:
        return np.asarray(z.z).reshape(-1, 3)[n:, 1:]
    if not np.isfinite(x).all():
        return None, "nonfinite"
    mu = x.mean(0)
    factor = max(1.0, (norm(B @ x) / r).max())
    best = None
    for slack in (0.0, 1e-10, 1e-9, 1e-8, 1e-7):
        q = mu + (x - mu) / (factor * (1 + slack)) + y[0]
        d = P.upper(q)
        if d is not None and P.radius(max(d[i] for i in S)) <= cap:
            return P.radius(max(d)), "locked"
        if d is not None:
            best = min(P.radius(max(d)), best if best is not None else 10**100)
    return best, "over" if best is not None else "motion"


def extra(y, h, builder=None):
    start = now()
    n = len(y)
    P = IntegerProof(y, h)
    full = tuple(range(n))
    stats = dict(attempt=0, bad=0, sub=0, full=0, ext=0, second=0)
    events = {}

    def record(S, L, U, why):
        assert 0 <= L <= U
        for t in LEVELS:
            if t not in events and U - L < t:
                events[t] = dict(
                    S=S,
                    L=L,
                    U=U,
                    why=why,
                    size=len(S),
                    used=len(S),
                    **stats,
                    ns=now() - start,
                )

    S = simple(y, h) if n > 4 else full
    z = attempt(P, y, S, stats)
    best = 10**100
    status = "none"
    if z:
        l, u, best = z[:3]
        record(S, l, best, "first")
        if 1000 not in events and len(S) < n:
            stats["second"] += 1
            if builder is None:
                sec, status = propose(P, y, S, u + 1)
            else:
                sec, status = builder(P, y, S, u + 1, l + 999)
            if sec is not None:
                best = min(best, sec)
                record(S, l, best, "secondary" if status == "locked" else "unlocked")
    if 1000 not in events:
        a = attempt(P, y, full, stats)
        if a:
            best = min(best, a[2])
            if z:
                record(S, z[0], best, "bridge")
            record(full, a[0], best, "fallback")
    end = now() - start
    for t in LEVELS:
        if t not in events:
            events[t] = dict(
                S=[], L=-1, U=-1, size=n, used=n, why="unresolved", **stats, ns=end
            )
    events[1000]["ns"] = end
    return dict(events=events, status=status)


def bench(root, out, builder=None):
    if not __debug__:
        raise ValueError("Enable assertions")
    guard(out)
    if list(out.iterdir()):
        raise ValueError("Fresh directory required")
    methods = ("D0", "B1", "B3") if builder is None else ("D0", "B1", "B3", "B4")

    def dispatch(m, y, h):
        if m == "B4":
            return extra(y, h, builder)
        return extra(y, h) if m == "B3" else run(m, y, h)

    for m in methods:
        y = np.array([[i, (-1.0) ** i] for i in range(9)])
        h = [100000] * 8
        z = dispatch(m, y, h)
        assert all(0 <= a["L"] <= a["U"] < a["L"] + t for t, a in z["events"].items())
    data = frozen(paths(root))
    assert len(data) == 1141 and sum(len(y) for p, y, h in data) == 58946
    random.Random(191905).shuffle(data)
    hist = {}
    hashes = {}
    for r in range(3):
        f = out / f"private_round{r}.jsonl"
        with f.open("x", encoding="utf8") as writer:
            for i, (p, y, h) in enumerate(data):
                j = (i + r) % len(methods)
                for m in methods[j:] + methods[:j]:
                    z = dispatch(m, y, h)
                    sig = (
                        [
                            {k: v for k, v in e.items() if k != "ns"}
                            for e in z["events"].values()
                        ],
                        z.get("status"),
                    )
                    if r:
                        assert hist[p, m] == sig
                    else:
                        hist[p, m] = sig
                    writer.write(
                        json.dumps(dict(path=p, method=m, **z), separators=(",", ":"))
                        + "\n"
                    )
        hashes[r] = sha(f)
        print("extra completed", r + 1, flush=True)
    lock = out / "lock.json"
    lock.write_text(json.dumps(hashes, indent=2), encoding="utf8")
    print("locked", sha(lock), flush=True)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        bench(*map(Path, sys.argv[1:]))
