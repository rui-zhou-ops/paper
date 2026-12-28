"""Offline adversarial checks. Standard library only, no individual trajectories."""

from pathlib import Path
from random import Random
from itertools import accumulate, combinations, product
import csv
from space19_cert import F, push, transpose, add, limits, certificate

P = Path(__file__).resolve().parent / "results/space19"
O = (0, 0)


def prefix():
    x = [0, -1, 0, 1, 2, 1]
    a = [0, 0, F(1, 4), F(1, 10), F(-1, 20)]
    b = [F(1, 5), 0, 0, 0]
    g = [z[0] for z in transpose([(v, 0) for v in a], [(v, 0) for v in b], [1] * 5)]
    mass = list(accumulate(map(abs, g)))
    assert mass[-1] == 1 and sum(g) == 0
    y = [v + (1 if q > 0 else -1) for v, q in zip(x, g)]
    assert (
        sum(q * v for q, v in zip(g, y)) - sum(map(abs, a)) - 2 * sum(map(abs, b)) == 1
    )
    assert all(abs(j - i) <= 1 for i, j in zip(x, x[1:]))
    special = [
        mass[i] for i in range(5) if abs(a[i]) < sum(map(abs, b[max(0, i - 1) : i + 1]))
    ]
    assert special == [F(1, 5), F(3, 5)] and 1 - mass[3] in special
    changes = 0
    for m in (10, 13, 100, 500, 1024):
        grid = {F(j * j, 2 * m * m) for j in range(m + 1)}
        cuts = grid | {1 - u for u in grid} | set(special)
        t = mass[3]
        assert t not in cuts
        l = t - max(v for v in cuts if v < t)
        r = min(v for v in cuts if v > t) - t
        assert 0 < l <= g[3] and 0 < r <= g[4]
        for offset in (-l, r):
            z = g.copy()
            z[3] += offset
            z[4] -= offset
            assert sum(z) == 0 and sum(map(abs, z)) == 1 and sum(z[:4]) != sum(g[:4])
            assert sum(q * (yi - xi) for q, yi, xi in zip(z, y, x)) == 1
            changes += 1
        # Extreme choices with their actual barycentric weights.
        assert (r * l * l + l * r * r) / (l + r) <= (l + r) ** 2 / 4
    for j in range(1, 10000):
        assert (2 * j + 1) ** 2 <= 9 * j * j
    for q in (0, F(1, 10**20), 1, 10**20):
        alpha = F(1, 16 * (q + 1))
        assert (8 * q + 2) * alpha / (1 - 4 * alpha) < F(1, 2)
    print("Folded-boundary counterexamples", changes)


def hull(points):
    def lower(pts):
        out = []
        for x, y in pts:
            while len(out) > 1:
                a, b = out[-2]
                c, d = out[-1]
                if (c - a) * (y - b) > (d - b) * (x - a):
                    break
                out.pop()
            out.append((x, y))
        return out

    ps = sorted(set(points))
    if len(ps) < 3:
        return ps
    return lower(ps)[:-1] + lower(reversed(ps))[:-1]


def clip(poly, i, h):
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if a[i] <= h:
            out.append(a)
        if (a[i] < h < b[i]) or (b[i] < h < a[i]):
            t = F(h - a[i], b[i] - a[i])
            out.append(tuple(x + t * (y - x) for x, y in zip(a, b)))
    return out


def box(poly, i, l, r):
    return [
        tuple(-x for x in z)
        for z in clip([(-x, -y) for x, y in clip(poly, i, r)], i, -l)
    ]


def reachable(y, mask, q):
    # Exact 2D forward elimination. Reachable states are (position, previous displacement).
    v = F(11, 2)
    span = 10 + len(y) * v
    poly = list(product([-span, span], [-v, v]))
    poly = hull(poly)
    for i, b in enumerate(y):
        if i:
            if i >= 2:
                poly = hull((x, w + s) for x, w in poly for s in [-5, 5])
                poly = box(poly, 1, -v, v)
            poly = [(x + w, w) for x, w in poly]
        if i in mask:
            poly = box(poly, 0, b - q, b + q)
        if not poly:
            return False
    return True


def alternate():
    count = reject = 0
    for n in range(3, 11):
        m = (n - 1) // 2
        y = [F(0)] * n
        for i in range(m):
            y[2 * i + 1] = (-1) ** i * F(7, 2)

        def E(r):
            k = min(m, max(0, r - 2))
            return F(k, 1 + k)

        for r in range(n + 1):
            for mask in combinations(range(n), r):
                assert reachable(y, mask, E(r)), (n, mask)
                count += 1
            if E(r) > 0:
                k = min(m, r - 2)
                mask = [0, 2 * k] + list(range(1, 2 * k, 2))
                assert not reachable(y, mask, E(r) - F(1, 10**9))
                reject += 1
            for diff in (0, F(1, 10**8), -F(1, 10**8)):
                eta = E(n) - E(r) + diff
                if eta > 0:
                    exact = next(j for j in range(n + 1) if E(n) - E(j) < eta)
                    formula = 0 if E(n) < eta else 2 + 1 // (eta + F(1, m + 1))
                    assert exact == formula
    print("C1 rational reachable polygons: feasible", count, "infeasible", reject)


def overlapping():
    rng = Random(191923)
    cases = 0
    for n in range(3, 15):
        for _ in range(12):
            h = [rng.choice([1, 3, 41, 1000000]) for i in range(n - 1)]
            a = [(rng.randint(-9, 9), 0) for i in h]
            b = [(F(rng.randint(-9, 9), l * r), 0) for l, r in zip(h, h[1:])]
            g = transpose(a, b, h)
            for k in range(1, n - 1):
                total = [O] * n
                s = 0
                for j in range(1 - k, n):
                    aa = [x if j <= i < j + k else O for i, x in enumerate(a)]
                    bb = [x if j <= i + 1 < j + k else O for i, x in enumerate(b)]
                    piece = transpose(aa, bb, h)
                    assert all(
                        j - 1 <= i <= j + k or x == O for i, x in enumerate(piece)
                    )
                    total = list(map(add, total, piece))
                    s += sum(abs(x) for x, _ in piece)
                assert total == [(x * k, 0) for x, _ in g]
                assert s <= k * sum(abs(x) for x, _ in g) + 2 * sum(
                    abs(x) for x, _ in a
                ) + 2 * sum(abs(x) * (l + r) for (x, _), l, r in zip(b, h, h[1:]))
                cases += 1
    assert limits([100000] * 199, F(1, 2), F(1, 10)) == (126, 23)
    assert limits([100000] * 5, F(1, 10), F(1, 10)) == (6, 3)
    print("Signed overlap tests", cases)


def transfers():
    # The extreme endpoints force radius >= 1. x_i=3i attains 1 on the full grid.
    # A deliberately wasteful multiplier charges the second edge in reverse.
    yy = [(i, 0) for i in [-1, 3, 6, 9, 12, 16]]
    aa = [(i * 10**15, 0) for i in [5, -6, 5, 5, 5]]
    assert certificate(yy, [100000] * 5, [0, 3, 4, 5], aa, [O] * 4) == (0, 999999)
    count = 0
    for h in product((1, 7, 200000), repeat=4):
        t = list(accumulate(h, initial=0))
        for i in range(5):
            for rule in [(a,) for a in range(5) if a != i] + [
                (a, b) for a, b in combinations(range(5), 2) if a < i < b
            ]:
                g = [O] * 5
                a = [O] * 4
                b = [O] * 3
                push(i, (2, -3), rule, t, g, a, b)
                assert g == transpose(a, b, h)
                if len(rule) == 2:
                    l, r = rule
                    value = sum(
                        F(abs(x) * u * v * (u + v), 2)
                        for (x, _), u, v in zip(b, h, h[1:])
                    )
                    assert value == (t[i] - t[l]) * (t[r] - t[i])
                else:
                    assert sum(abs(x) * u for (x, _), u in zip(a, h)) == 2 * abs(
                        t[rule[0]] - t[i]
                    )
                count += 1
    print("Unequal-grid transfers", count)


def rows(file):
    with file.open(encoding="utf8") as f:
        return list(csv.DictReader(f, delimiter="\t" if file.suffix == ".tsv" else ","))


def summaries():
    refs = rows(P / "discovery.tsv")
    old = rows(P.parent / "space18/literature.tsv")
    keys = lambda recs: {x["DOI"].strip().lower() for x in recs}
    assert (
        len(refs) == 320
        and len(keys(refs)) == 319
        and len(keys(refs) - keys(old)) == 282
    )
    assert {(int(x["query"]), int(x["rank"])) for x in refs} == set(
        product(range(1, 17), range(1, 21))
    )
    tables = {}
    for name, key, excluded in (
        ("cert", "", "max_old max_new"),
        ("field", "method", ""),
        ("split", "kind", ""),
    ):
        source = rows(P / (name + ".csv"))
        tab = {}
        for z in source:
            s, t = z.pop("group"), int(z.pop("um"))
            method = z.pop(key) if key else ""
            item = tab.setdefault((t, method), {})
            assert s not in item
            item[s] = {k: int(v) for k, v in z.items()}
        assert len(tab) == dict(cert=3, field=12, split=6)[name]
        tables[name] = tab
        for group in tab.values():
            sites = ("08", "09", "10", "13")
            assert set(group) == set(sites) | {"all", "long"}
            assert group["long"]["n"] == 963 and group["all"]["n"] == 1141
            for k, v in group["all"].items():
                fn = max if k in excluded.split() else sum
                assert v == fn(group[s][k] for s in sites)
            for s, v in group.items():
                if name == "cert":
                    assert v["merged"] - v["bridge"] == v["gain"] - v["lost"]
                    assert (
                        v["both"]
                        == v["bridge"] + v["gain"]
                        <= v["dual"]
                        <= v["optimal"]
                        <= v["n"]
                    )
                if name == "split":
                    assert (
                        v["overlap"]
                        == v["trivial"] + v["nonempty"]
                        == v["implicit"] + v["gain"] - v["lost"]
                    )
                    assert v["sum_best"] <= min(v["sum_implicit"], v["sum_overlap"])
                if name != "cert" and s == "all":
                    assert v["positions"] == 58946
    for t, A, B, C in zip(
        [1000, 10000, 100000], [1107, 1110, 1128], [60, 94, 257], [60, 61, 206]
    ):
        assert tables["cert"][t, ""]["all"]["merged"] == A
        box = tables["split"][t, "box"]
        assert (box["all"]["overlap"], box["all"]["implicit"]) == (B, C)
        for meth, tag in (("old_box", "raw"), ("new_box", "overlap")):
            for site, rec in tables["field"][t, meth].items():
                assert (
                    rec["shorter"] == box[site][tag]
                    and rec["total"] == box[site]["sum_" + tag]
                )
    print("SPACE19 public totals and DOI archive OK")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    prefix()
    alternate()
    overlapping()
    transfers()
    summaries()
