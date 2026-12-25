"""Integer combined checks including two blocks sharing one knot and dynamic packing."""

from space18_triangle import combinations, P, json, F
from space17_verify import S, sq, sub, up, verify
import space17_verify as older
from space18_helly import uniform


def separation(y, w, t):
    assert len(y) == 5 and len(w) == 7
    assert all(len(p) == 2 and all(type(q) == int for q in p) for p in y + w)
    g = [[0, 0] for _ in y]
    for part, op in ((w[:4], [-1, 1]), (w[4:], [1, -2, 1])):
        for i, x in enumerate(part):
            for j, c in enumerate(op):
                for k in range(2):
                    g[i + j][k] += x[k] * c
    assert all(sum(a[k] for a in g) == 0 for k in range(2))
    dot = sum(a * b for p, z in zip(g, y) for a, b in zip(p, z))
    cost = S * (3 * sum(map(up, w[:4]))) + 8 * (S // 100) * sum(map(up, w[4:]))
    return (dot - cost - 1) // sum(map(up, g)) - t * S


def pair(z):
    # 9 positions, two conflicting groups of five. Every 4-subset gets a full interior path.
    y, w, X = z["y"], z["w"], z["X"]
    assert (z["r"], z["t"], z["n"], z["kind"]) == (4, 20, 9, "shared")
    assert len(y) == 9 and len(w) == 2 and len(X) == 126
    for I, x in zip(combinations(range(9), 4), X):
        assert len(x) == I[-1] - I[0] + 1
        assert all(len(p) == 2 and all(type(u) == int for u in p) for p in x)
        v = [sub(b, a) for a, b in zip(x, x[1:])]
        assert max(map(sq, v)) <= (3 * S) ** 2
        assert max(sq(sub(b, a)) for a, b in zip(v, v[1:])) <= (8 * S // 100) ** 2
        assert all(sq(sub(y[i], x[i - I[0]])) <= (20 * S) ** 2 for i in I)
    d = min(separation(y[4 * i : 4 * i + 5], a, 20) for i, a in enumerate(w))
    assert d >= S // 2 and d == z.get("strict_nm", d)
    return d


def bounds(old, new):
    base = older.bounds(old)
    rows = []
    for a in base:
        t, r, cm, n = [a[i] for i in ["t", "r", "cm", "n"]]
        width = r
        if r == 5:
            for k in range(5, n):
                if 8 * uniform(k)[1] > cm:
                    break
                width = k + 1
        upper = (n - 1) // width
        items = []
        for z in old + new:
            if z["t"] != t or z["r"] < r or z["strict_nm"] < 10**7 * cm:
                continue
            if z["kind"] == "isolated":
                items.append((z["n"], 1))
            elif z["kind"] == "shared":
                items.append((9, 2))
        best = [0]
        for length in range(1, n + 1):
            best.append(
                max(
                    [best[-1]] + [best[length - k] + c for k, c in items if k <= length]
                )
            )
        if r == 2 or r == 3 or r == 4 and cm <= 10 or cm == 1:
            lower = upper
            route = {
                2: "previous",
                3: "triangle" if t == 10 else "fold",
                4: "arc",
                5: "previous",
            }[r]
        else:
            lower = max(a["lower"], best[-1])
            route = "packing"
        assert a["lower"] <= lower <= upper <= a["upper"]
        rows.append(
            dict(
                t=t,
                r=r,
                cm=cm,
                n=n,
                old_low=a["lower"],
                old_high=a["upper"],
                low=lower,
                high=upper,
                width=width,
                method=route,
            )
        )
    return rows


def check():
    if not __debug__:
        raise ValueError("Enable assertions")
    old = json.loads((older.P / "witnesses.json").read_bytes())
    new = json.loads((P / "blocks.json").read_bytes())
    for a in old + new:
        if a["kind"] == "shared":
            pair(a)
        else:
            assert verify(a) == a["strict_nm"]
    res = bounds(old, new)
    print(
        "intervals",
        len(res),
        "sharp",
        sum(z["low"] == z["high"] for z in res),
        "improved",
        sum((z["old_low"], z["old_high"]) != (z["low"], z["high"]) for z in res),
    )
    return res


if __name__ == "__main__":
    check()
