"""Synthetic only. Exhaustive small subsets and adversarial scalar regression checks."""

from itertools import combinations
from pathlib import Path
import csv, sys
from space19h_algo import np, nano
from threadpoolctl import threadpool_limits


def rotation(n):
    u = np.asarray([(1, 0), (0, 1), (-1, 0), (0, -1)] * n, dtype=np.int64)[: n + 1]
    e = u[:-1]
    b = e.copy()
    b[[0, -1]] = 0
    g = -2 * b
    g[1:] += b[:-1]
    g[:-1] += b[1:]
    return u, g, -0.04 * e + 0.01 * g / np.linalg.norm(g, axis=1)[:, None]


def perturb(n, sets):
    u, g, _ = rotation(n)
    count = 0
    for S in sets:
        s = len(S)
        if s == 0 or s == n:
            continue
        l = next(i for i in range(n) if i not in S)
        r = -np.ones(n, dtype=np.int64)
        r[0] = r[-1] = 0
        r[list(S)] = 1
        r[l] -= sum(r) + n - 2
        c = np.zeros(n, dtype=np.int64)
        c[0] = r[0]
        c[-1] = -r[-1]
        for j in range(1, n - 2):
            c[j + 1] = c[j - 1] + r[j] + 1
        a = -r
        a[1] += c[1]
        a[-2] -= c[-2]
        a[0] = a[-1] = 0
        Z = a[:, None] * u[:-1] + 2 * c[:, None] * u[1:]
        assert np.array_equal((Z * g).sum(axis=1), 2 * r)
        assert ((np.diff(Z, n=2, axis=0) * u[1 : n - 1]).sum(axis=1) == -2).all()
        assert np.max((Z * Z).sum(axis=1)) <= 64 * s * s
        count += 1
    return count


def allsets(n):
    for r in range(1, n + 1):
        yield from combinations(range(n), r)


def scalar(n):
    y = np.zeros((n, 2))
    for i in range((n - 1) // 2):
        y[2 * i + 1, 0] = 0.05 * (-1) ** i
    return y


def enumerate_values(name, y, h):
    n = len(y)
    N = set(range(n))
    ranges = np.zeros((n + 1, 4), dtype=np.int64)
    joint = np.zeros((n + 1, n + 1, 2), dtype=np.int64)
    tested = 0
    for S in allsets(n):
        r = len(S)
        a, b = nano(y, h, tuple(sorted(N - set(S)))) if r > 1 else (0, 0)
        assert 0 <= a <= b < 10**18
        ranges[r, :2] = np.maximum(ranges[r, :2], [a, b])
        span = S[-1] - S[0] + 1
        joint[r, span] = np.maximum(joint[r, span], [a, b])
        if S[-1] - S[0] + 1 == r:
            ranges[r, 2:] = np.maximum(ranges[r, 2:], [a, b])
        tested += 1
    ranges = np.maximum.accumulate(ranges, axis=0)
    if name == "scalar":
        joint = np.maximum.accumulate(np.maximum.accumulate(joint, axis=0), axis=1)
        for s in range(1, n + 1):
            for w0 in range(1, n + 1):
                k0 = min((n - 1) // 2, max(0, s - 2), (w0 - 1) // 2)
                x0, x1 = joint[s, w0]
                assert x0 - 1 <= 10**7 * k0 / (k0 + 1) <= x1 + 1
    assert ranges[-1, 0] <= ranges[(n + 3) // 2, 1] or name == "rotation"
    for r, (p, q, w, v) in enumerate(ranges):
        if name == "scalar":
            k = min((n - 1) // 2, max(0, r - 2))
            assert p - 1 <= 10**7 * k / (k + 1) <= q + 1
        if name == "rotation":
            if 1 <= r < n:
                assert 10**7 - q + 1 >= 10**7 / (160 * r * r)
            if 3 <= r < n:
                assert 10**7 - w - 1 <= 2 * 10**7 * np.pi**2 / (r - 1) ** 2
        yield dict(family=name, n=n, r=r, P_lo_nm=p, P_hi_nm=q, Q_lo_nm=w, Q_hi_nm=v)
    assert tested == 2**n - 1


def main(folder):
    rng = np.random.default_rng(191922)
    count = sum(perturb(n, allsets(n)) for n in range(4, 14))
    for n in [15, 20, 40, 80, 161, 321]:
        sets = [tuple(i for i in range(n) if i != l) for l in range(n)]
        sets += [tuple(rng.choice(n, r, replace=False)) for r in range(1, n)]
        count += perturb(n, sets)
    print("Perturbations", count, flush=True)
    data = []
    for n in range(3, 10):
        h = [100000] * (n - 1)
        data += list(enumerate_values("scalar", scalar(n), h))
        if n >= 4:
            data += list(enumerate_values("rotation", rotation(n)[2], h))
    for i in range(32):
        n = 4 + i % 4
        h = list(map(int, rng.integers(40000, 310000, n - 1)))
        y = np.zeros((n, 2))
        y[:, 0] = rng.normal(size=n) * [0.03, 0.3, 4.0, 30.0][i // 4 % 4]
        data += list(enumerate_values("unequal" + str(i), y, h))
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "synthetic.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)
    print(len(data), sum(2 ** r["n"] - 1 for r in data if r["r"] == 0))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    with threadpool_limits(limits=1):
        main(Path(sys.argv[1]))
