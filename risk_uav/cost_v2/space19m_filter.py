"""Supplement after primary lock. Fixed translations with monotone reach."""

from space19m_search import (
    T,
    norm,
    search,
    offsets,
    screen,
    analytic,
    verdict,
    run,
    Counter,
)


def shifts(t, D):
    scale = min(t, 2 * D * (T // 1000)) // 5
    return [(0, 0)] + [
        (x * scale, y * scale)
        for x in range(-5, 6)
        for y in range(-5, 6)
        if x * x + y * y == 25
    ]


def barriers(box, t, D):
    choices = shifts(t, D)
    d = choices[-1][0]
    n = len(box)
    reach = [n] * len(choices)
    out = [n] * n
    t2 = t * t
    for i in range(n - 1, -1, -1):
        x, y, e = box[i]
        # All shifts fit if the box lies within t-d of zero.
        if (abs(x) + e) ** 2 + (abs(y) + e) ** 2 > (t - d) ** 2:
            for k, (u, v) in enumerate(choices):
                if (abs(x - u) + e) ** 2 + (abs(y - v) + e) ** 2 > t2:
                    reach[k] = i
        out[i] = max(reach)
    return out


def trial(method, data):
    if method == "B1" or data is None:
        return run("B1", data)
    y, h, c, D, Y, a, b, lo, hi = data
    if b - a <= 2:
        return run("B1", data)
    E, t = offsets(data)
    limit = barriers(E, t, D)
    k = Counter()

    def judge(i, j):
        k["checked"] += 1
        if j <= limit[i]:
            k["barrier"] += 1
            return False, "barrier"
        if method == "B4":
            tag = screen(E[i:j], t)
            if tag:
                k[tag] += 1
                return False, tag
        u = analytic(Y, h, D, i, j, lo, hi)
        if u is not None:
            k["analytic"] += 1
            return u, "analytic"
        return verdict(y, h, i, j, lo, hi, k), "solve"

    (start, W), proof, ok = search(len(Y), a, b, judge)
    return dict(A=start, W=W, full=ok, proof=proof, **k)


def check():
    from random import Random
    from space19m_search import shift_ok

    rng = Random(19)
    for i in range(200):
        D = 1
        u = T // 10000
        t = i * u
        E = [
            (
                rng.randint(-210, 210) * u,
                rng.randint(-210, 210) * u,
                rng.randint(0, 3) * u,
            )
            for j in range(16)
        ]
        z = barriers(E, t, D)
        assert len(shifts(t, D)) == 13
        for i in range(len(E)):
            for j in range(i + 1, len(E) + 1):
                assert (j <= z[i]) == any(
                    shift_ok(E[i:j], a, b, t) for a, b in shifts(t, D)
                )
    print("27200 directional filter comparisons")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    check()
