"""Active set search for consecutive five-observation obstructions; no road data."""

from space18_spin import *
from math import comb


def extend(x, i, j, n):
    return np.vstack(
        (
            x[0] + np.arange(-i, 0)[:, None] * (x[1] - x[0]),
            x,
            x[-1] + np.arange(1, n - j)[:, None] * (x[-1] - x[-2]),
        )
    )


def subsets(n, r):
    return sorted(combinations(range(n), r), key=lambda s: s[-1] - s[0])


def cold(n):
    out = set()
    for i in range(0, n - 1, 4):
        out.update(combinations(range(i, i + 5), 4))
    for m in [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]:
        for left in range(0, n - m):
            for pattern in [
                (1, 2),
                (1, m - 1),
                (m - 2, m - 1),
                (2, 4),
                (m - 4, m - 2),
                (m - 3, m - 1),
                (1, 3),
                (2, m - 2),
            ]:
                if 0 < pattern[0] < pattern[1] < m:
                    out.add((left, left + pattern[0], left + pattern[1], left + m))
    return sorted(out)


def inspect(y, t, sets, limit=45, alpha=0.08):
    n = len(y)
    S = np.array(sets, dtype=np.int32)
    seen = 0
    pool = []
    while len(S):
        test = tuple(map(int, S[0]))
        v, x = gap(y, test, alpha)
        seen += 1
        if v > t + 1e-6:
            pool.append((float(v), test))
            if len(pool) >= limit:
                break
            S = S[1:]
        else:
            q = extend(x, test[0], test[-1], n)
            a = norm(q - y) < t + 1e-6
            a[list(test)] = True
            S = S[~a[S].all(axis=1)]
    return sorted(pool, reverse=True), seen


def spiral(r, k, t, degree=118.5):
    a = np.deg2rad(degree * np.arange(k * r + 1))
    return (t + 0.54) * np.c_[np.cos(a), np.sin(a)]


def trial(base, k, t, ang, name=None, loops=24, goal=0.5):
    guard(base)
    r = 4
    n = r * k + 1
    label = f"spin_{k}_{t}_{ang}" + ("" if name is None else "_" + Path(name).stem)
    y = spiral(r, k, t, ang)
    if name:
        z = json.loads(Path(name).read_bytes())
        y = np.array(z["y"])
        assert len(y) == n
    init = Chain(r, k, t, "grid", sets=cold(n)[:5])
    w = init.step(y)
    sets = subsets(n, r)
    active = set(cold(n))
    tic = time.perf_counter()
    for it in range(loops):
        model = Chain(r, k, t, "grid", sets=sorted(active))
        a = model.iterate(w, 12 if it < 3 else 8)
        if not a:
            print("early stop")
            break
        y = np.array(a["y"])
        w = np.array(a["w"])
        pool, seen = inspect(y, t, [p for p in sets if p not in active], 24)
        a.update(
            angle=ang, loop=it, active=[list(s) for s in sorted(active)], pool=pool
        )
        save(base / (label + "_" + str(it) + ".json"), a)
        print(
            label,
            it,
            len(active),
            a["val"],
            len(pool),
            pool[:2],
            seen,
            round(time.perf_counter() - tic, 2),
            flush=True,
        )
        if not pool:
            if a["val"] > goal + 0.0002 or a["it"] < 3:
                break
        active.update(s for v, s in pool)
        del model
    return a


if __name__ == "__main__":
    trial(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        int(sys.argv[3]),
        float(sys.argv[4]),
        *sys.argv[5:],
    )
