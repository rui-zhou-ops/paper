"""Separate, first-threshold only. Defer the full dual and try a parabolic upper bound."""

from space19g_algo import (
    IntegerProof,
    first,
    now,
    closed,
    options,
    local,
    fitted,
    np,
    accumulate,
    US,
    sq,
    run,
)
from space19g_bench import (
    sha,
    guard,
    frozen,
    paths,
    threadpool_limits,
    Path,
    sys,
    json,
    random,
    perf_counter,
    warm,
    bound,
)
from math import isqrt
from itertools import combinations

EXTRA = ("G4", "G8", "G6", "G9", "G7")


def up(vec):
    s = sq(tuple(vec))
    a = isqrt(s)
    return a + int(a * a != s)


def reject(P, T, K, q):
    if q < 0:
        return False
    i, j, k = K
    l = T[j] - T[i]
    r = T[k] - T[j]
    H = l + r
    D = P.D
    y = P.y
    a = up(c - b for b, c in zip(y[i], y[k]))
    cap = 30 * H * D - a * US
    if cap < 0:
        return False
    d = up(H * v - r * u - l * w for u, v, w in zip(y[i], y[j], y[k]))
    diff = max(0, d * US - 2 * q * D * H)
    return diff * US <= 4 * l * r * D * H and diff * H <= cap * l * r


def solve(m, y, h):
    if m not in ("G8", "G9"):
        return run(m, y, h)["events"][1000]
    start = now()
    full = tuple(range(len(y)))
    P = IntegerProof(y, h)
    z = fitted(P, y, full, True)
    if z is None:
        out = run("D0", y, h)["events"][1000]
        out.update(retry=1, ns=now() - start)
        return out
    lo, _, U, w = z
    diag = dict(
        skip=0, late=0, queries=0, crops=0, reject=0, retry=0, improved=0, introduced=0
    )

    def select():
        if U < 1000:
            return (), 0, "empty"
        T = list(accumulate(h, initial=0))
        tt = np.array(T, dtype=float) / US
        seed = tuple(int(i) for i in first(y, tt, 2 * (U - 999) / US - 1e-12) if i >= 0)
        if seed:
            l = closed(P, seed)
            if U - l < 1000:
                return seed, l, "pair" if len(seed) == 2 else "triple"
            diag["reject"] += 1
        diag["late"] = 1
        rows = P.rows(w)
        base = P.lower(rows, full)
        S, L, why = full, base, "full"
        order = sorted(full, key=lambda i: (-sq(rows[2][i]), i)) if rows else full
        for k in range(2, len(y)):
            K = tuple(sorted(order[:k]))
            l = P.lower(rows, K)
            if U - l < 1000:
                S, L, why = K, l, "dual"
                break
            diag["crops"] += 1
            q = local(y, h, K)
            if q and U - q[0] < 1000:
                S, L, why = K, q[0], "crop"
                break
        if m == "G9" and 2 <= len(S) <= 10:
            for K in options(S):
                if diag["queries"] >= 64:
                    break
                diag["queries"] += 1
                l = closed(P, K) if len(K) <= 3 else 0
                if U - l >= 1000 and len(K) > 2:
                    if len(K) == 3 and reject(P, T, K, base - 1000):
                        diag["skip"] += 1
                        continue
                    diag["crops"] += 1
                    q = local(y, h, K)
                    if q:
                        l = max(l, q[0])
                if U - l < 1000:
                    diag.update(improved=1, introduced=len(set(K) - set(S)))
                    return K, l, "polish"
        return S, L, why

    S, L, why = select()
    assert 0 <= L <= U
    out = dict(
        S=S, L=L, U=U, why=why if U - L < 1000 else "unresolved", size=len(S), **diag
    )
    out["ns"] = now() - start
    return out


def test():
    warm()
    rng = np.random.default_rng(191909)
    cases = hits = 0
    for n in range(2, 10):
        h = list(map(int, rng.integers(30000, 260000, size=n - 1)))
        T = list(accumulate(h, initial=0))
        for scale in (0.05, 1, 10):
            y = rng.normal(size=(n, 2)) * scale
            P = IntegerProof(y, h)
            for K in combinations(range(n), 3):
                l, u, *_ = bound(y, h, K)
                for q in (max(0, l - 1), u, u + 50000):
                    if reject(P, T, K, q):
                        assert q >= l
                        hits += 1
                    cases += 1
            for m, ref in [("G8", "G6"), ("G9", "G7")]:
                z = solve(m, y, h)
                a = solve(ref, y, h)
                assert all(z[k] == a[k] for k in ["S", "L", "U", "why"])
    return dict(cases=cases, hits=hits)


def main(root, out):
    guard(out)
    assert not list(out.iterdir())
    lock = test()
    print(lock, flush=True)
    data = frozen(paths(root))
    assert len(data) == 1141 and sum(len(y) for p, y, h in data) == 58946
    random.Random(191909).shuffle(data)
    sig = {}
    lock["rounds"] = {}
    for r in range(3):
        file = out / f"private_round{r}.jsonl"
        start = perf_counter()
        with file.open("x", encoding="utf8") as f:
            for i, (p, y, h) in enumerate(data):
                j = (i + 2 * r) % 5
                for m in EXTRA[j:] + EXTRA[:j]:
                    z = solve(m, y, h)
                    s = {k: v for k, v in z.items() if k != "ns"}
                    if r:
                        assert s == sig[p, m]
                    else:
                        sig[p, m] = s
                    f.write(
                        json.dumps(dict(path=p, method=m, events={"1000": z})) + "\n"
                    )
        print(r, perf_counter() - start, flush=True)
        lock["rounds"][r] = sha(file)
    file = out / "lock.json"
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
