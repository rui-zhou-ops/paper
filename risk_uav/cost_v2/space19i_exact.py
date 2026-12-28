"""Proposal generation. Only a checked, fully extended integer proof is accepted."""

from space19i_verify import T, US, data, equation, check, contraction
from space19h_bench import frozen, paths, guard, sha, json, Path, sys, threadpool_limits
from space19g_algo import np, sp, cb, columns, IntegerProof
from space18_extend import solve as extend
from space18_force import raw
from itertools import chain
from collections import Counter
from math import sqrt


def model(y, h, S):
    n = len(y)
    dt = np.asarray(h, dtype=float) / US
    v, r, t, b, c = columns(y, dt, np.asarray(S, dtype=np.int64))
    A = sp.csc_matrix((v, r, t), shape=(len(b), len(c)))
    s = cb.DefaultSettings()
    s.verbose = False
    s.max_threads = 1
    s.tol_gap_abs = s.tol_gap_rel = s.tol_feas = 1e-11
    ans = cb.DefaultSolver(
        sp.csc_matrix((len(c), len(c))),
        c,
        A,
        b,
        [cb.SecondOrderConeT(3)] * (len(b) // 3),
        s,
    ).solve()
    x = np.asarray(ans.x)
    m = np.asarray(ans.z)[::3]
    if (
        min(x[-1], m[: len(S)].sum()) <= 0
        or not np.isfinite(m).all()
        or not np.isfinite(x).all()
    ):
        return
    caps = b[3 * len(S) :: 3]
    return x[:-1], x[-1], m, caps


def near(q):
    return int(round(float(q) * T))


def rnd(v, u):
    return (v + u // 2) // u


def fit(y, h, act, x, r, alpha):
    Q, L, fn = equation(y, h, act)
    Z = list(map(near, [*x, r * r, *alpha]))
    d = len(Z)
    H = Q * T * T
    for it in range(8):
        g, J = fn(Z)
        A = np.array([[x / (Q * T) for x in row] for row in J])
        try:
            B = np.linalg.inv(A)
        except np.linalg.LinAlgError:
            return
        if not np.isfinite(B).all() or np.max(np.abs(B)) > 1e18:
            return
        B = [list(map(near, row)) for row in B]
        delta = [rnd(sum(c * v for c, v in zip(row, g)), H) for row in B]
        if max(map(abs, delta)) < 10**10:
            break
        Z = [z - w for z, w in zip(Z, delta)]
        if min(Z[len(x) :]) < -T or max(map(abs, Z)) > 10**12 * T:
            return
    if min(Z[len(x) :]) <= 0:
        return
    a, b, c, U = contraction(B, g, J, L, Q)
    R = 2 * (a // U + 1)
    if a + R * (b + R * c) >= R * U or min(Z[len(x) :]) <= R:
        return
    return dict(Z=Z, act=act, B=B, radius=R)


def link(cert, y, h, S):
    a, b = S[0], S[-1] + 1
    n = b - a
    cert.update(S=S, outer=[])
    if n < len(y):
        Y = y - y[a]
        X = np.array([v / T for v in cert["Z"][: 2 * n]]).reshape(n, 2)
        for slack in [1e-5, 1e-8, 1e-10]:
            outside = extend(Y, h, a, b - 1, X, slack)
            cert["outer"] = [
                list(map(near, p)) for i, p in sorted(outside, key=lambda u: u[0])
            ]
            try:
                check(y, h, cert)
                return cert
            except AssertionError:
                pass
    else:
        try:
            check(y, h, cert)
            return cert
        except AssertionError:
            pass


def certify(y, h, diag):
    P = IntegerProof(y, h)
    if raw(P.y, h, P.D):
        return dict(S=[])
    n = len(y)
    f = model(y, h, list(range(n)))
    if f is None:
        diag["full"] += 1
        return
    weights = f[2][:n]
    order = sorted(range(n), key=lambda i: -weights[i])
    seen = set()

    def positions():
        for tol in [1e-7, 1e-5, 1e-9, 1e-11, 1e-3]:
            yield [i for i in range(n) if weights[i] > tol]
        for k in range(2, min(10, n) + 1):
            yield sorted(order[:k])

    for S in positions():
        if len(S) < 2 or tuple(S) in seen or S[-1] - S[0] >= 40:
            continue
        seen.add(tuple(S))
        a, b = S[0], S[-1] + 1
        N = b - a
        K = [j - a for j in S]
        H = h[a : b - 1]
        Y = data(y[a:b], H, 0)
        case = model(y[a:b], H, K)
        diag["models"] += 1
        if case is None:
            continue
        x, r, lam, caps = case
        mu = lam[len(S) :]
        if min(lam[: len(S)]) < 1e-13:
            continue
        tried = set()
        for tol in [1e-7, 1e-5, 1e-9, 1e-11, 1e-3]:
            active = [i for i, v in enumerate(mu) if v > tol]
            if (
                tuple(active) in tried
                or len(S) + len(active) > 2 * N + 1
                or len(S) + 2 * len(active) < N
            ):
                continue
            tried.add(tuple(active))
            act = K + [N + i for i in active]
            alpha = [*lam[: len(S)], *(mu[active] * r / caps[active])]
            cert = fit(Y, H, act, x, r, alpha)
            diag["square"] += 1
            if cert is None:
                continue
            diag["stationary"] += 1
            if link(cert, y, h, S):
                return cert
            diag["no_link"] += 1


def synthetic(folder):
    samples = []
    for n in (3, 4, 5, 6, 9, 12, 20):
        b = np.asarray([(1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0)] * n)[:n]
        y = -0.04 * b
        b[0] = b[-1] = 0
        g = -2 * b
        g[1:] += b[:-1]
        g[:-1] += b[1:]
        y += 0.01 * g / np.linalg.norm(g, axis=1)[:, None]
        h = [100000] * (n - 1)
        z = certify(y, h, Counter())
        assert z and check(y, h, z) == n
        if n < 7:
            samples.append(dict(size=n, y=y.tolist(), h=h, cert=z))
    for y, h, k in [
        ([[0, 0], [3, 0.08], [6, 0]], [100000, 100000], 3),
        ([[0, 0], [4, 0.2]], [100000], 2),
        ([[0, 0], [0.25, 0.3], [0.3, 0]], [80000, 105000], 3),
        ([[0, 0], [0, 0], [0, 0.18], [0, 0], [0, 0]], [100000] * 4, 3),
    ]:
        y = np.asarray(y, dtype=float)
        z = certify(y, h, Counter())
        assert z and check(y, h, z) == k, (k, len(y), z and z["S"])
        samples.append(dict(size=k, y=y.tolist(), h=h, cert=z))
    for v in samples:
        orig = v["cert"]
        for altered in [
            dict(orig, radius=10 * T),
            dict(orig, B=[[0] * len(orig["Z"]) for _ in orig["Z"]]),
            dict(orig, Z=[-1] * len(orig["Z"])),
        ]:
            try:
                check(v["y"], v["h"], altered)
            except AssertionError:
                continue
            raise ValueError("Corruption not caught")
    print(len(samples))
    if folder:
        folder.mkdir(exist_ok=True, parents=True)
        (folder / "examples.json").write_text(
            json.dumps(samples, separators=(",", ":")) + "\n", newline="\n"
        )


def run(root, dest):
    guard(dest)
    f = dest / "private_exact.jsonl"
    with f.open("x") as file:
        for i, (p, y, h) in enumerate(frozen(paths(root))):
            diag = Counter()
            c = certify(y, h, diag)
            file.write(
                json.dumps(dict(path=p, diag=diag, cert=c), separators=(",", ":"))
                + "\n"
            )
            if (i + 1) % 100 == 0:
                print(i + 1, flush=True)
    (dest / "exact.lock").write_text(sha(f))
    print(sha(f))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        if len(sys.argv) <= 2:
            synthetic(Path(sys.argv[1]) if len(sys.argv) == 2 else None)
        else:
            run(*map(Path, sys.argv[1:]))
