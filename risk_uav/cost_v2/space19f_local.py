"""19F-B. Localize all cardinality-minimal supports, using only new F2 and D0 receipts."""

from functools import lru_cache
from collections import Counter
from space19f_bridge import connect, F, sub, scale
from space19f_algo import METHODS, US, UNIT, IntegerProof, attempt, stats, now, width
from space19d_bench import sha, paths, guard, json, Path, sys, threadpool_limits
from space16_data import cone
from space14_primal import grid


def receipts(dest, round_id):
    folder = dest / "timed"
    lock = json.loads((folder / "lock.json").read_bytes())
    file = folder / f"private_round{round_id}.jsonl"
    assert sha(file) == lock["rounds"][str(round_id)]
    tab = {}
    for line in file.read_bytes().splitlines():
        r = json.loads(line)
        key = r["path"], r["method"]
        assert key not in tab
        tab[key] = r
    assert len(tab) == len(METHODS) * 1141
    return tab


def intervals(S, n):
    for i, c in enumerate(S):
        l = (S[i - 1] + c) // 2 + 1 if i else 0
        r = (c + S[i + 1]) // 2 if i + 1 < len(S) else n - 1
        q = 0
        row = []
        while True:
            a, b = max(l, c - q), min(r, c + q)
            row.append((a, b))
            if a == l and b == r:
                break
            q = max(1, 2 * q)
        yield row


def bounds(S, n, blocks):
    # Use only actual hits. Every passing support must meet each certified interval.
    m = len(blocks)
    lower = 0 if not S else max(2, m)
    Wlo = max(lower, blocks[-1][0] - blocks[0][1] + 1) if m else lower
    exact = lower == len(S)
    all_hi = (
        blocks[-1][1] - blocks[0][0] + 1 if m and m == len(S) else (0 if not S else n)
    )
    Jhi = width(S) if exact else n
    assert Wlo <= width(S) <= Jhi <= all_hi <= n
    return dict(
        hits=m,
        klow=lower,
        cert_k=int(exact),
        Wlo=Wlo,
        Whi=width(S),
        Jhi=Jhi,
        all_hi=all_hi,
        Wtight=int(Wlo == width(S)),
        Jtight=int(Wlo == Jhi),
        fixed_span=int(Wlo == all_hi),
        shrink=int(all_hi < n),
        pos_bound=int(all_hi < n and bool(S)),
    )


def evaluate(y, h, S, L):
    n = len(y)
    if S and L < 1000:
        return {
            tag: dict(
                hits=0,
                klow=0,
                cert_k=0,
                Wlo=0,
                Whi=width(S),
                Jhi=n,
                all_hi=n,
                Wtight=0,
                Jtight=0,
                fixed_span=0,
                shrink=0,
                pos_bound=0,
                ns=0,
            )
            for tag in ["uniform", "actual", "joint", "union"]
        }
    q = L - 1000
    t0 = now()
    P = IntegerProof(y, h)
    rows = list(intervals(S, n))
    setup = now() - t0

    @lru_cache(None)
    def side(i, j):
        Y = y[i:j]
        H = h[i : j - 1]
        if j - i == 1:
            x = Y
        else:
            x = cone(Y, H, 30, 8, slack=1e-8)[0]
        proof = IntegerProof(Y, H)
        d = proof.upper(x)
        if d is None or proof.radius(max(d)) > q:
            return None
        return [tuple(F(b, UNIT) for b in a) for a in grid(x)]

    def link(a, b):
        if a == 0 or b == n - 1:
            x = side(b + 1, n) if a == 0 else side(0, a)
            return "open" if x is not None else "miss"
        left = side(0, a)
        right = side(b + 1, n)
        if left is None or right is None:
            return "no_side"
        t = [F(dt, US) for dt in h[a - 1 : b + 1]]
        e = F(h[a - 2], 2 * US) if a > 1 else F(0)
        f = F(h[b + 1], 2 * US) if b + 2 < n else F(0)
        u = scale(1 / (2 * e), sub(left[-1], left[-2])) if e else (0, 0)
        w = scale(1 / (2 * f), sub(right[1], right[0])) if f else (0, 0)
        return connect(t, e, f, u, w, sub(right[0], left[-1]))

    def joint(a, b):
        K = tuple(range(a)) + tuple(range(b + 1, n))
        z = attempt(P, y, K, stats())
        return z is not None and z[1] <= q

    ans = {}
    fits = {}
    begin = now()
    for r in rows:
        for a, b in r:
            fits[a, b] = link(a, b)
    tm = now() - begin
    checks = Counter(fits.values())
    start = now()
    coupled = {v: joint(*v) for v in fits}
    tj = now() - start
    for tag in ("uniform", "actual", "joint", "union"):
        blocks = []
        for r in rows:
            for a, b in r:
                flag = fits[a, b]
                use = (
                    flag in ("uniform", "open")
                    if tag == "uniform"
                    else flag in ("uniform", "actual", "open")
                )
                if tag == "joint":
                    use = coupled[a, b]
                if tag == "union":
                    use = use or coupled[a, b]
                if use:
                    blocks.append((a, b))
                    break
        cost = tm + tj if tag == "union" else tj if tag == "joint" else tm
        ans[tag] = dict(**bounds(S, n, blocks), ns=setup + cost if S else 0)
    ans["checks"] = dict(
        calls=len(fits),
        solves=side.cache_info().misses,
        coupled=sum(coupled.values()),
        **checks,
    )
    return ans


def main(root, dest):
    guard(dest)
    tab = receipts(dest, 0)
    folder = dest / "local"
    guard(folder)
    file = folder / "private_local.jsonl"
    with file.open("x", encoding="utf8") as f:
        for j, (p, _, _, y, h) in enumerate(paths(root)):
            e = tab[p, "F2"]["events"]["1000"]
            base = tab[p, "D0"]["events"]["1000"]
            assert e["U"] == base["U"] and 0 <= e["U"] - e["L"] < 1000
            z = evaluate(y, h, tuple(e["S"]), max(base["L"], e["L"]))
            f.write(json.dumps(dict(p=p, **z)) + "\n")
            if j % 250 == 249:
                print(j + 1, flush=True)
    assert j == 1140
    lock = folder / "lock.json"
    lock.write_text(json.dumps({"rows": sha(file)}))
    print("local locked", sha(lock))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
