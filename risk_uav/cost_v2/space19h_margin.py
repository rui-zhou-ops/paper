"""Post hoc per-row margins. Rebuild prefixes and candidates before reading either lock."""

from space19h_exact import (
    enclose,
    proof,
    rows,
    integer,
    US,
    Q,
    IntegerProof,
    fitted,
    sq,
    norm,
    div,
    np,
    raw,
    Path,
    sys,
    guard,
    sha,
    json,
    frozen,
    paths,
    threadpool_limits,
)
from space19g_algo import columns, ratio, sp, cb


def precise(y, h, S):
    n = len(y)
    dt = np.array(h, float) / US
    data, row, ptr, b, c = columns(y, dt, np.asarray(S, dtype=np.int64))
    mat = sp.csc_matrix((data, row, ptr), shape=(len(b), len(c)))
    settings = cb.DefaultSettings()
    settings.verbose = False
    settings.max_threads = 1
    settings.tol_gap_abs = settings.tol_gap_rel = settings.tol_feas = 1e-12
    z = cb.DefaultSolver(
        sp.csc_matrix((len(c), len(c))),
        c,
        mat,
        b,
        [cb.SecondOrderConeT(3)] * (len(b) // 3),
        settings,
    ).solve()
    x = np.array(z.x[:-1]).reshape(n, 2)
    w = np.array(z.z).reshape(-1, 3)[len(S) :, 1:]
    if not np.isfinite(x).all() or not np.isfinite(w).all():
        return
    center = x.mean(0)
    m = max(1.0, ratio(x, dt))
    for u in (0, 1e-12, 1e-11, 1e-10, 1e-9, 1e-8, 1e-7):
        X = integer(center + (x - center) / (m * (1 + u)) + y[0])
        if all(sq(v) <= cap**2 for v, cap in rows(X, h)):
            return X, w


def one(y, h):
    n = len(y)
    N = tuple(range(n))
    P = IntegerProof(y, h)
    if raw(P.y, h, P.D):
        return [], []
    full = fitted(P, y, N)
    order = (
        sorted(N, key=lambda i: (-sq(full[3][2][i]), i))
        if full and full[3]
        else list(N)
    )
    z = enclose(y, h, N, precise)
    L = max(full[0] * US if full else 0, z[2] if z else 0)
    must = set()
    S = N

    def drop(i):
        K = N[:i] + N[i + 1 :]
        if len(K) == 1:
            return L > 0
        a, b = K[0], K[-1] + 1
        z = precise(y[a:b], h[a : b - 1], tuple(j - a for j in K))
        if z is None:
            return False
        X, _ = z
        return all(
            sq(tuple(u * P.D - v * Q for u, v in zip(X[j - a], P.y[j])))
            < (L * P.D) ** 2
            for j in K
        )

    for k in range(1, min(10, n) + 1):
        if drop(order[k - 1]):
            must.add(order[k - 1])
        if k >= 2 and k < len(S):
            K = tuple(sorted(order[:k]))
            if proof(P, y, h, K, precise):
                S = K
        assert must.issubset(S)
        if len(S) == len(must):
            break
    return S, sorted(must)


def run(root, dest):
    guard(dest)
    out = dest / "private_margin.jsonl"
    with out.open("x") as file:
        for i, (p, y, h) in enumerate(frozen(paths(root))):
            S, M = one(y, h)
            file.write(json.dumps(dict(path=p, S=S, must=M)) + "\n")
            if (i + 1) % 250 == 0:
                print(i + 1, flush=True)
    (dest / "margin.lock").write_text(sha(out))
    print(sha(out))


def evaluate(root, dest, out):
    from space19h_eval import historical, publish, groups, load, pd, Counter

    file = dest / "private_margin.jsonl"
    assert sha(file) == (dest / "margin.lock").read_text()
    a = {z["path"]: z for z in map(json.loads, file.read_bytes().splitlines())}
    old, _ = load(dest)
    d, _ = historical(root, root / "space19f")
    assert set(a) == set(old) == set(d.index)
    entries = []
    for p, r in d.iterrows():
        m = set(a[p]["must"]) | set(old[p]["must"])
        assert m <= set(a[p]["S"]) and m <= set(old[p]["S"])
        lower = max(
            r.k,
            old[p]["lower"],
            4 if not r.exact and (old[p]["strict"] or r.E3hi < r.lo) else 0,
        )
        upper = min(
            len(old[p]["S"]), 3 if r.exact else r.n, 2 if r.route == "pair" else r.n
        )
        l = max(lower, len(m))
        u = min(upper, len(a[p]["S"]))
        assert l <= u
        entries.append(
            dict(
                path=p,
                lower=l,
                upper=u,
                closed=l == u,
                was=lower == upper,
                improve=l > lower,
                shrink=u < upper,
                compressed=0 < len(a[p]["S"]) < r.n,
                more=l > r.k,
                trivial=u == r.n and l < u,
            )
        )
    df = pd.DataFrame(entries).set_index("path")
    report = []
    tally = []
    for name, x in groups(d):
        e = df.loc[x.index]
        report.append(dict(group=name, n=len(e), **e.sum().to_dict()))
        for (l, u), v in sorted(
            Counter(zip(e.lower, np.where(e.upper > 10, 11, e.upper))).items()
        ):
            tally.append(dict(group=name, lower=l, upper_or_11plus=u, n=v))
    publish(report, out, "margin")
    publish(tally, out, "margin_ranges")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        (run if len(sys.argv) == 3 else evaluate)(*map(Path, sys.argv[1:]))
