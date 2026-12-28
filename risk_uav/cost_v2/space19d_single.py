"""Post-hoc single-cap cardinality audit. Takes locked outputs, never selects for benchmark."""

from itertools import accumulate, combinations
from math import isqrt, lcm
from space19d_algo import IntegerProof, transpose, US, np, stencils, sq
from space19d_structure import fit, single
from space19d_tables import cases
from space19d_eval import (
    loadrounds,
    old,
    paths,
    Path,
    guard,
    sys,
    threadpool_limits,
    pd,
)


def acceleration_lower(y, h, S):
    # Crop at the outer selected indices by constant-velocity continuation.
    i, j = min(S), max(S)
    y = y[i : j + 1]
    h = h[i:j]
    S = tuple(a - i for a in S)
    n = len(y)
    P = IntegerProof(y, h, "turn")
    B, r = stencils(np.array(h) / US, 30, 8)
    J = slice(n - 1, None)
    _, w = fit(y, B[J], r[J], J, S)
    a, b, g = P.rows(w)
    # Preserve zero total mass and zero first moment using the two endpoints.
    t = list(accumulate(h, initial=0))
    H = t[-1]
    M = lcm(*(l * r for l, r in zip(h, h[1:])))
    q = [[0, 0] for i in range(n)]
    for i, (x, z) in enumerate(g):
        for d, v in enumerate((x, z)):
            if i in S:
                q[i][d] += v * H * M
            else:
                q[0][d] += v * (H - t[i]) * M
                q[-1][d] += v * t[i] * M
    # Reconstruct the acceleration multipliers by two exact prefix sums.
    b = [[0, 0] for _ in range(n - 2)]
    for d in (0, 1):
        accum = weighted = 0
        for i, (l, r) in enumerate(zip(h, h[1:])):
            accum += q[i][d]
            weighted += accum * l
            b[i][d], rem = divmod(weighted, l * r)
            assert rem == 0
    assert not any(map(sq, a)) and transpose(a, b, h) == q
    assert all(i in S or not sq(z) for i, z in enumerate(q))
    return P.lower((a, b, q), tuple(range(n)))


def speed_pair(y, h):
    P = IntegerProof(y, h, "speed")
    t = list(accumulate(h, initial=0))
    v = 0
    for i, j in combinations(range(len(y)), 2):
        x, z = P.y[i]
        u, w = P.y[j]
        d = isqrt(sq((x - u, z - w)) * US**2) // P.D
        v = max(v, (d - 30 * (t[j] - t[i])) // 2)
    return v


def run(root, dest, out):
    if not __debug__:
        raise ValueError("Enable assertions")
    guard(dest)
    _, e = loadrounds(dest, "extra")
    a = cases(root, dest)
    hist = old(root)["support"]
    records = []
    for p, s, m, y, h in paths(root):
        r = a.loc[p]
        if r.exact:
            continue
        # Cross-check the refactored single-cap solve against the frozen diagnostic.
        for mode in ("speed", "turn"):
            l, u = single(y, h, mode)
            assert l == r[mode + "_lo"] and min(u, r.hi) == r[mode + "_hi"]
        if not r.hard:
            continue
        k = int(r.k)
        z = hist.loc[p]
        prev = int(z["opt" + str(k - 1) + "_lo"])
        assert prev >= 1000
        prior_upper = int(z.lo) - prev
        shortage = int(r.turn_lo) - prior_upper
        chosen = e[0][p, "D7"]["events"]["1000"]["S"]
        best = calls = 0
        for S in combinations(chosen, k):
            calls += 1
            l = acceleration_lower(y, h, S)
            assert l <= r.turn_hi
            best = max(best, l)
            if int(r.turn_hi) - best < 1000:
                break
        gap = int(r.turn_hi) - best
        speed = int(r.speed_hi)
        sp2 = speed_pair(y, h) if speed >= 1000 else 0
        assert sp2 <= speed
        records.append(
            dict(
                k=k,
                fixed=r.need == k,
                low=int(shortage >= 1000),
                high=int(gap < 1000),
                same=int(shortage >= 1000 and gap < 1000),
                shortage=shortage,
                gap=gap,
                calls=calls,
                empty=int(speed < 1000),
                pair=int(r.speed_lo >= 1000 and speed - sp2 < 1000),
                two_gap=speed - sp2,
            )
        )
    d = pd.DataFrame(records)
    assert len(d) == 113
    rows = []
    for name, x in [
        ("hard", d),
        ("hard4", d[d.k == 4]),
        ("hard56", d[d.k > 4]),
        ("fixed", d[d.fixed]),
        ("pack", d[~d.fixed]),
    ]:
        rows.append(
            dict(
                group=name,
                count=len(x),
                turn_ge_k=x.low.sum(),
                turn_le_k=x.high.sum(),
                turn_equal=x.same.sum(),
                min_shortage_L=x.shortage.min(),
                max_k_gap_U=x.gap.max(),
                subsets=x.calls.sum(),
                speed_zero=x["empty"].sum(),
                speed_two=x.pair.sum(),
                max_two_gap_U=x.two_gap.max(),
            )
        )
    print(rows[0])
    pd.DataFrame(rows).to_csv(out / "single.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run(*map(Path, sys.argv[1:]))
