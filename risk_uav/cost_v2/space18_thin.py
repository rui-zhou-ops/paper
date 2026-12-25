"""Post hoc challenge, keeping the primary benchmark untouched."""

import space18_bench as bench
from space18_speed import Engine as Primary, exact_lower, fit, full, US, V, A
from space18_bench import np, pd, Path, sys

MODES = ("reuse", "line", "screen", "adjacent", "thin")


def indices(n):
    # Dyadic, aligned at both ends. At scale d, O(n/d) pairs and triples.
    q = np.arange(n - 2)
    left = [np.zeros_like(q)]
    mid = [q + 1]
    right = [np.full_like(q, n - 1)]
    a = []
    b = []
    d = 1
    while d < n:
        x = np.arange(0, n - d, d)
        a.append(x)
        b.append(x + d)
        if (n - 1) % d:
            a.append(n - 1 - x - d)
            b.append(n - 1 - x)
        if 2 * d < n:
            s = np.arange(0, n - 2 * d, d)
            left.append(s)
            mid.append(s + d)
            right.append(s + 2 * d)
            if (n - 1) % d:
                left.append(n - 1 - s - 2 * d)
                mid.append(n - 1 - s - d)
                right.append(n - 1 - s)
        d *= 2
    a, b, l, j, r = map(np.concatenate, (a, b, left, mid, right))
    assert len(a) < 4 * n and len(l) < 5 * n
    return a, b, l, j, r


def cheap(y, tt, T, ix):
    ns = len(y)
    t = np.asarray(tt, dtype=float) / US
    x, z = y[:, 0], y[:, 1]
    if ix is None:
        excess = np.diff(x) ** 2 + np.diff(z) ** 2 - (2 * T / US + V * np.diff(t)) ** 2
        i = int(excess.argmax())
        if excess[i] > 0 and exact_lower(y, tt, T, (i, i + 1)):
            return "pair"
        return None
    a, b, l, j, r = ix
    excess = (
        (x[b] - x[a]) ** 2 + (z[b] - z[a]) ** 2 - (2 * T / US + V * (t[b] - t[a])) ** 2
    )
    i = int(excess.argmax())
    if excess[i] > 0 and exact_lower(y, tt, T, (int(a[i]), int(b[i]))):
        return "pair"
    if ns < 3:
        return None
    p, q = t[j] - t[l], t[r] - t[j]
    u = p + q
    d = (u * x[j] - q * x[l] - p * x[r]) ** 2 + (u * z[j] - q * z[l] - p * z[r]) ** 2
    e = d - (u * (2 * T / US + 0.5 * A * p * q)) ** 2
    i = int(e.argmax())
    if e[i] > 0 and exact_lower(y, tt, T, (int(l[i]), int(j[i]), int(r[i]))):
        return "triple"
    return None


class Engine(Primary):
    def __init__(self, mode):
        super().__init__(mode if mode in MODES[:3] else "line")
        self.variant = mode
        self.index_cache = {}

    def decide(self, y, h, T):
        n = len(y)
        if self.variant in MODES[:3] or n == 1:
            return super().decide(y, h, T)
        self.stats["calls"] += 1
        tt = [0] + np.cumsum(h, dtype=np.int64).tolist()
        t0 = tt[-1] // 2
        tt = [v - t0 for v in tt]
        if fit(y, tt, T, 1):
            self.stats["affine"] += 1
            return True
        thin = self.variant == "thin"
        if thin and n not in self.index_cache:
            self.index_cache[n] = indices(n)
        tag = cheap(y, tt, T, self.index_cache.get(n) if thin else None)
        if tag:
            self.stats[tag] += 1
            return False
        if thin and n >= 3 and fit(y, tt, T, 2):
            self.stats["quadratic"] += 1
            return True
        return full(y, h, T, self.templates, self.stats)


def run(root, dest, old):
    # All operations in a fresh Python process. Only inject the compared methods.
    bench.MODES = MODES
    bench.Engine = Engine
    for name in ("cuts", "tight", "fixed"):
        bench.run(root, dest, name)
        for i in range(10):
            key = f"{name}_{i:02d}.csv"
            main = pd.read_csv(old / key, dtype=str)
            test = pd.read_csv(dest / key, dtype=str)
            cols = ["site", "threshold", "digest", "items", "answer", "calls"]
            assert set(map(tuple, main[cols].values)) == set(
                map(tuple, test[cols].values)
            )
            for m in MODES[:3]:
                cols2 = [c for c in test if c not in ("rank", "ns")]
                assert main[main["mode"] == m][cols2].to_dict("records") == test[
                    test["mode"] == m
                ][cols2].to_dict("records")
        print("crosschecked", name, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
