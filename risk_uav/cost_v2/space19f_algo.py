"""19F. The selection routine receives only the trajectory grid, targets, and method."""

from itertools import combinations, accumulate
from math import isqrt
from space19e_algo import (
    run as baseline,
    now,
    LEVELS,
    IntegerProof,
    sq,
    attempt,
    closed,
    US,
)
from space14_primal import UNIT

METHODS = ("D0", "F1", "A1", "F2", "A2")


def width(S):
    return S[-1] - S[0] + 1 if S else 0


def key(S):
    return len(S), width(S), S


def stats():
    return dict(full=0, sub=0, bad=0, attempt=0)


def refine(y, h, t, initial, exchange):
    S = tuple(initial["S"])
    U = initial["U"]
    L = initial["L"]
    n = len(y)
    counts = dict(
        deletions=0,
        swaps=0,
        lowered=0,
        tighter=0,
        protected=0,
        queries=0,
        removals=0,
        filtered=0,
        failures=0,
        attempts=0,
        conic=0,
    )

    def result():
        assert 0 <= L <= U < L + t and (len(S), width(S)) <= key(initial["S"])[:2]
        return dict(L=L, U=U, S=S, size=len(S), why="checked", **counts)

    if initial["why"] == "unresolved":
        return dict(initial, **counts)
    if len(S) < 2:
        return result()
    P = IntegerProof(y, h)
    full = tuple(range(n))
    times = list(accumulate(h, initial=0))
    memo = {S: L}
    essential = set()
    inspected = set()

    def probe(Y, H, K, Q):
        c = stats()
        z = attempt(Q, Y, K, c)
        counts["attempts"] += c["attempt"]
        counts["conic"] += c["full"] + c["sub"]
        if z is None:
            counts["failures"] += 1
        return z

    def lower(K):
        if K in memo:
            return memo[K]
        counts["queries"] += 1
        i, j = K[0], K[-1]
        if len(K) == 2:
            a, b = P.y[i]
            x, z = P.y[j]
            v = isqrt(sq((a - x, b - z)) * US**2)
            l = max(0, (v - 30 * (times[j] - times[i]) * P.D) // (2 * P.D))
        else:
            l = closed(P, K) if len(K) == 3 else 0
            if U - l >= t:
                Y = y[i : j + 1]
                H = h[i:j]
                z = probe(Y, H, tuple(x - i for x in K), IntegerProof(Y, H))
                if z:
                    l = max(l, z[0])
        assert 0 <= l <= U
        memo[K] = l
        return l

    def proper(B):
        if len(B) > 10:
            return sorted((B[:i] + B[i + 1 :] for i in range(len(B))), key=key)
        return sorted(
            (K for k in range(2, len(B)) for K in combinations(B, k)), key=key
        )

    def changes(B):
        # One new position, any positive number of removals. The descent
        # order uses cardinality first and inclusive index span second.
        for k in range(max(len(essential) + 1, 2), len(B) + 1):
            batch = []
            for R in combinations(B, k - 1):
                if not essential.issubset(R):
                    continue
                for i in full:
                    if i in B:
                        continue
                    v = tuple(sorted((*R, i)))
                    if k == len(B) and width(v) >= width(B):
                        continue
                    batch.append(v)
            yield from sorted(batch, key=key)

    def choose(options):
        for K in options:
            if not essential.issubset(K):
                counts["filtered"] += 1
                continue
            l = lower(K)
            if U - l < t:
                return K, l
        return None

    while True:
        z = choose(proper(S))
        if z:
            S, L = z
            counts["deletions"] += 1
            continue
        if not exchange or len(S) > 10:
            break
        if len(S) == 2 and width(S) == 2:
            break
        if len(S) >= 3 and width(S) > len(S) or len(S) >= 4:
            for i in S:
                if i in inspected:
                    continue
                inspected.add(i)
                counts["removals"] += 1
                z = probe(y, h, full[:i] + full[i + 1 :], P)
                # l_s <= E(full), so u_minus <= l_s - t forces i into every passing set.
                if z and z[1] <= L - t:
                    essential.add(i)
                    counts["protected"] += 1
        if len(essential) == len(S):
            break
        z = choose(changes(S))
        if not z:
            break
        B = S
        S, L = z
        assert key(S)[:2] < key(B)[:2] and len(set(S) - set(B)) == 1
        counts["swaps"] += 1
        counts["lowered" if len(S) < len(B) else "tighter"] += 1
    return result()


def run(tag, y, h):
    if tag not in ("F1", "F2"):
        return baseline(tag, y, h)
    started = now()
    seed = baseline("A2", y, h)["events"]
    ans = {}
    for t in sorted(LEVELS):
        before = now()
        e = refine(y, h, t, seed[t], tag == "F2")
        e["ns"] = now() - started if t == 1000 else seed[t]["ns"] + now() - before
        ans[t] = e
    return dict(events=ans)
