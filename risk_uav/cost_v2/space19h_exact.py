"""Exact equality by enclosing a true restricted optimum. Only fresh H receipts as input."""

from space19h_algo import IntegerProof, fitted, sq, accumulate, US, local, np, isqrt
from space19h_bench import frozen, paths, Path, guard, sys, sha, json, threadpool_limits
from space19d_algo import transpose, cone, extend
from space18_force import raw

Q = US**2


def top(d):
    u = isqrt(d)
    return u + int(u * u != d)


def norm(z):
    return top(sq(z))


def div(a, b):
    return -((-a) // b)


def diff(u, v):
    return (u[0] - v[0], u[1] - v[1])


def integer(x):
    return [tuple(int(round(float(r) * Q)) for r in p) for p in x]


def slack(P, U):
    T = list(accumulate(P.h, initial=0))
    n = len(T)
    for i in range(n - 1):
        b, c = T[i], T[i + 1]

        def proves():
            for w in range(1, n):
                for j in range(max(0, i - w + 1), min(i + 1, n - w)):
                    k = j + w
                    a, d = T[j], T[k]
                    cap = (
                        30 * (d - a) * US
                        - 2 * U * 1000
                        - 4 * ((b - a) * (c - a) + (d - c) * (d - b))
                    )
                    if cap > 0 and sq(diff(P.y[k], P.y[j])) * Q**2 < (P.D * cap) ** 2:
                        return True
            return False

        if not proves():
            return False
    return True


def rows(X, h):
    v = [diff(b, a) for a, b in zip(X, X[1:])]
    for u, l in zip(v, h):
        yield u, 30 * l * US
    for u, v1, l, r in zip(v, v[1:], h, h[1:]):
        yield (l * v1[0] - r * u[0], l * v1[1] - r * u[1]), 4 * l * r * (l + r)


def enclose(y, h, S, precise=None):
    """Return a rational centre, displacement radii and lower bound (all pm)."""
    P = IntegerProof(y, h)
    n = len(y)
    omitted = tuple(i for i in range(n) if i not in S)
    if precise is not None:
        ans = precise(y, h, S)
        if ans is None:
            return
        X, w = ans
        R = [cap for z, cap in rows(X, h) if sq(z) <= cap**2]
        assert len(R) == 2 * n - 3
    else:
        for shrink in (2e-10, 1e-8, 1e-6):
            x, _, _, _, w = cone(y, h, 30, 8, omitted, shrink)
            if w is None or not np.isfinite(w).all():
                return
            X = integer(x)
            R = [cap for z, cap in rows(X, h) if sq(z) <= cap**2]
            if len(R) == 2 * n - 3:
                break
        else:
            return
    D, Y = P.D, P.y

    def distance(i):
        return div(norm(tuple(u * D - v * Q for u, v in zip(X[i], Y[i]))), D)

    U = max(distance(i) for i in S)
    a, b, g = P.rows(w)
    gg = [v if i in S else [0, 0] for i, v in enumerate(g)]
    gg[0] = [-sum(v[i] for v in gg[1:]) for i in range(2)]
    u = v = 0
    aa = []
    for (x, z), (c, d), (r, s) in zip(a, g, gg):
        u += c - r
        v += d - s
        aa.append((x + u, z + v))
    assert gg == transpose(aa, b, h) and all(gg[i] == [0, 0] for i in omitted)
    dot = abs(sum(x * u + z * v for (x, z), (u, v) in zip(gg, Y))) * Q // D
    cost = sum(norm(v) * r for v, r in zip(aa + b, R))
    M = sum(map(norm, gg))
    if M == 0 or dot <= cost:
        return
    L = (dot - cost) // M
    C = U * M + cost - dot
    assert C >= 0 and L <= U

    def bound(r, u):
        k = isqrt(sq(u))
        return min(2 * r, top(div(8 * r * C, k))) if k else 2 * r

    # A position with zero multiplier is still in the ball if selected.
    err = [bound(U, gg[i]) if i in S else 10**40 for i in range(n)]
    acc = [bound(r, u) for u, r in zip(b, R[n - 1 :])]
    # Propagate between successive selected positions via a discrete Green kernel.
    T = list(accumulate(h, initial=0))
    for a, d in zip(S, S[1:]):
        dt = T[d] - T[a]
        for i in range(a + 1, d):
            v = (T[d] - T[i]) * err[a] + (T[i] - T[a]) * err[d]
            for j in range(a + 1, d):
                v += div(
                    (T[min(j, i)] - T[a]) * (T[d] - T[max(j, i)]) * acc[j - 1],
                    h[j - 1] * h[j],
                )
            err[i] = div(v, dt)
            if distance(i) + err[i] > L:
                return
    return X, err, L


def proof(P, y, h, S, precise=None):
    a, b = S[0], S[-1]
    if len(S) == len(y):
        return True
    data = enclose(y[a : b + 1], h[a:b], tuple(j - a for j in S), precise)
    if data is None:
        return False
    X, err, L = data
    if a == 0 and b == len(y) - 1:
        return True
    e = [0] * a + err + [0] * (len(y) - 1 - b)
    delta = [x + z for x, z in zip(e, e[1:])]
    uncertainty = delta + [
        r * x + l * z for x, z, l, r in zip(delta, delta[1:], h, h[1:])
    ]
    outside = [i < a or i + 1 > b for i in range(len(h))] + [
        i < a or i + 2 > b for i in range(len(h) - 1)
    ]
    anchor = np.asarray(X, float) / Q
    margins = (0.01, 0.0001, 1e-7)
    if precise is not None:
        caps = [r for _, r in rows([(0, 0)] * len(y), h)]
        margin = np.array(
            [u / r + 1e-8 for u, r, used in zip(uncertainty, caps, outside) if used]
        )
        if max(margin) >= 1:
            return False
        margins = (margin,)
    for shrink in margins:
        free = extend(y, h, a, b, anchor, shrink)
        Z = [None] * len(y)
        Z[a : b + 1] = X
        for i, r in free:
            Z[i] = integer([r])[0]
        if any(
            sq(tuple(u * P.D - v * Q for u, v in zip(Z[i], P.y[i]))) > (L * P.D) ** 2
            for i, _ in free
        ):
            continue
        if all(
            norm(z) + d <= r
            for (z, r), d, test in zip(rows(Z, h), uncertainty, outside)
            if test
        ):
            return True
    return False


def inspect(y, h, rep, L, U):
    n = len(y)
    N = tuple(range(n))
    P = IntegerProof(y, h)
    strict = slack(P, U)
    if raw(P.y, h, P.D):
        assert L == 0
        return dict(strict=strict, lower=0, S=[], must=[], tested=0, zero=True)
    full = fitted(P, y, N)
    order = (
        sorted(N, key=lambda i: (-sq(full[3][2][i]), i))
        if full and full[3]
        else list(N)
    )
    if full:
        L = max(L, full[0] * 1000)
    tested = set()
    must = set()
    best = N
    attempts = 0
    for K in [tuple(rep)] + [
        tuple(sorted(order[:i])) for i in range(2, min(10, n) + 1)
    ]:
        if len(K) < 2:
            continue
        for i in sorted(set(K) - tested):
            tested.add(i)
            z = local(y, h, N[:i] + N[i + 1 :])
            if z and z[1] * 1000 < L:
                must.add(i)
        assert must.issubset(best)
        if len(K) < len(best) and must.issubset(K):
            attempts += 1
            if proof(P, y, h, K):
                best = K
        if len(best) == len(must):
            break
    return dict(
        strict=strict,
        lower=max(2, len(must)),
        S=best,
        must=sorted(must),
        tested=len(tested),
        attempts=attempts,
        zero=False,
    )


def main(root, folder):
    lock = json.loads((folder / "bench/lock.json").read_text())
    f = folder / "bench/private_0.jsonl"
    assert sha(f) == lock["files"]["0"]
    table = {
        (e["path"], e["m"]): e["z"] for e in map(json.loads, f.read_text().splitlines())
    }
    guard(folder)
    out = folder / "private_exact.jsonl"
    with out.open("x") as file:
        for i, (p, y, h) in enumerate(frozen(paths(root))):
            r = table[p, "H2"]
            z = inspect(y, h, r["S"], max(r["L"], table[p, "G4"]["L"]), r["U"])
            file.write(json.dumps(dict(path=p, **z)) + "\n")
            if (i + 1) % 200 == 0:
                print(i + 1, flush=True)
    (folder / "exact.lock").write_text(sha(out))
    print(sha(out))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
