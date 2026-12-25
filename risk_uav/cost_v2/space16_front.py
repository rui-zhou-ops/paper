"""Combinatorial lower bound plus checked trajectories; optional separation by duality."""

from space16_data import *
from space15_kernel import schedule, zero, peaks
from space15_combo import audit
from fractions import Fraction as F
from itertools import accumulate
from math import isqrt


def witnesses(y, h, V, A, T):
    n = len(y)
    t = np.array(list(accumulate(h, initial=0))) / US
    i, k = np.triu_indices(n, 1)
    c = norm(y[k] - y[i]) - V * (t[k] - t[i]) > 2 * T / 100 + 1e-8
    pair = np.zeros((n, n), bool)
    pair[i[c], k[c]] = True
    E = list(zip(i[c].tolist(), k[c].tolist()))
    for i in range(n - 2):
        j, k = np.triu_indices(n - i - 1, 1)
        j += i + 1
        k += i + 1
        keep = ~(pair[i, j] | pair[i, k] | pair[j, k])
        j, k = j[keep], k[keep]
        l, r = t[j] - t[i], t[k] - t[j]
        delta = norm(y[j] - y[i] - (l / (l + r))[:, None] * (y[k] - y[i]))
        good = delta > A / 2 * l * r + 2 * T / 100 + 1e-8
        E.extend((i, int(a), int(b)) for a, b in zip(j[good], k[good]))
    # Recheck every lower-bound constraint over exact input ratios, even near a threshold.
    rows = [tuple(F(float(x)) for x in v) for v in y]
    time = [F(int(x), US) for x in accumulate(h, initial=0)]
    for e in E:
        i, k = e[0], e[-1]
        if len(e) == 2:
            dev = [x - z for x, z in zip(rows[k], rows[i])]
            radius = F(T, 50) + V * (time[k] - time[i])
        else:
            j = e[1]
            l, r = time[j] - time[i], time[k] - time[j]
            dev = [
                b - (r * a + l * c) / (l + r)
                for a, b, c in zip(rows[i], rows[j], rows[k])
            ]
            radius = F(T, 50) + A * l * r / 2
        assert sum(x * x for x in dev) > radius**2
    return E


def separate(y, h, V, A, T, Z, w, units=100):
    # Rebuild dual multipliers using integer acceleration rows
    # r*x[i]-(l+r)*x[i+1]+l*x[i+2], and adjust speed flows to annihilate omitted points.
    n = len(y)
    if w is None:
        return False
    S = 10**21
    speed = [[int(round(x * S)) for x in row] for row in w[: n - 1]]
    acc = [
        [int(round(x * S / (l + r))) for x in row]
        for row, l, r in zip(w[n - 1 :], h, h[1:])
    ]
    g = [[0, 0] for _ in y]
    for i, (row, l, r) in enumerate(zip(acc, h, h[1:])):
        for j, q in enumerate([r, -l - r, l]):
            for d in range(2):
                g[i + j][d] += q * row[d]
    for i, row in enumerate(speed):
        for d, v in enumerate(row):
            g[i][d] -= v
            g[i + 1][d] += v
    first = next(i for i in range(n) if i not in Z)
    for i in Z:
        for d in range(2):
            v = g[i][d]
            g[first][d] += v
            g[i][d] = 0
            for j in range(min(i, first), max(i, first)):
                speed[j][d] += v if i < first else -v

    # Independent verification of the corrected linear functional.
    assert all(g[i] == [0, 0] for i in Z)
    for i in range(n):
        for d in range(2):
            check = (speed[i - 1][d] if i else 0) - (speed[i][d] if i < n - 1 else 0)
            for j in range(max(0, i - 2), min(n - 2, i + 1)):
                check += acc[j][d] * (h[j + 1], -h[j] - h[j + 1], h[j])[i - j]
            assert g[i][d] == check

    def up(v):
        return isqrt(sum(x * x for x in v)) + 1

    left = abs(sum(x * F(float(t)) for row, b in zip(g, y) for x, t in zip(row, b)))
    right = (
        F(int(T), units) * sum(map(up, g))
        + F(V, US) * sum(l * up(row) for row, l in zip(speed, h))
        + F(A, 2 * US**2)
        * sum(l * r * (l + r) * up(row) for row, l, r in zip(acc, h, h[1:]))
    )
    return left > right


def profile(y, h, V, A, T):
    n = len(y)
    E = witnesses(y, h, V, A, T)
    initial = len(E)
    c2 = zero([e for e in E if len(e) == 2])
    c3 = zero(E)
    cache = {}
    extra = []
    for attempt in range(100):
        cap = zero(E)
        plans = schedule(n, E, cap, "prefix", ends=peaks(n, E))
        lower = [b for b, _ in plans]
        if not attempt:
            base = lower
        new = None
        for k, (b, subs) in enumerate(plans):
            audit(n, E, k, (b, subs))
            for i, j, z in subs:
                key = (i, j, z)
                if key in cache:
                    continue
                x, yh = y[i:j], h[i : j - 1]
                skip = tuple(p - i for p in z)
                q, _, hi, _, w = cone(x, yh, V, A, skip)
                bad = score(q, x, yh, V, A, T)
                if bad is not None and set(bad) == set(skip):
                    cache[key] = True
                    continue
                assert separate(x, yh, V, A, T, skip, w), (V, A, T, n, i, j, z, hi)
                # Attempt support reduction in time order. Minimality needs separate witnesses.
                gone = set(skip)
                for u in range(j - i):
                    if u in gone or j - i - len(gone) <= 2:
                        continue
                    mask = tuple(sorted(gone | {u}))
                    _, _, _, _, w = cone(x, yh, V, A, mask)
                    if separate(x, yh, V, A, T, mask, w):
                        gone.add(u)
                new = tuple(i + s for s in range(j - i) if s not in gone)
                assert len(new) >= 2 and new not in E
                break
            if new:
                break
        if not new:
            return dict(
                pair=c2,
                scalar=c3,
                cuts=cap,
                f0=lower[0],
                simple=base[0],
                profile=" ".join(map(str, lower)),
                weak=" ".join(map(str, base)),
                edges=initial,
                added=len(extra),
                sizes=" ".join(map(str, extra)) or "-",
                local_lb=zero([e for e in E if len(e) <= 3]),
            )
        extra.append(len(new))
        E.append(new)
    raise ArithmeticError("separation cap")


def run(root):
    base = root / "space16"
    paths0 = {p: (s, m, y, h) for p, s, m, y, h in paths(root)}
    for V, A in SETTINGS:
        tab = read(base / f"continuous_{V}_{A}.csv").set_index("path")
        for T in radii(V, A):
            dest = base / f"curves_{V}_{A}_{T}.csv"
            if dest.exists():
                continue
            rows = []
            for p, u in tab[tab["first"] > T].iterrows():
                site, m, y, h = paths0[p]
                try:
                    result = profile(y, h, V, A, T)
                except Exception:
                    print("failure", V, A, T, p, len(y), flush=True)
                    raise
                rows.append(
                    dict(path=p, site=site, mixed=m, n=len(y), v=V, a=A, t=T, **result)
                )
            df = pd.DataFrame(rows)
            save(dest, df)
            print(
                V,
                A,
                T,
                len(df),
                df[["pair", "scalar", "cuts", "simple", "f0", "added"]].sum().tolist(),
                flush=True,
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
