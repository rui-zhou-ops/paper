"""25L. Label-free, exact integer matching witnesses and quota allocation."""

from collections import defaultdict, deque

from capacity import LIMIT, UNIT, check, layers, profile

SWITCHES = ("base", "R", "S", "RS")
MODELS = (*SWITCHES, "P", "RP", "SP", "RSP", "RSI")
ARMS = (
    *MODELS,
    *(("" if m == "base" else m) + "G" for m in MODELS if m != "RSI"),
    "RSPH",
)
PRIMARY = "RSPG"


def spec(arm):
    check(arm in ARMS, "Unknown method")
    return (arm[:-1] or "base", arm[-1]) if arm.endswith(("G", "H")) else (arm, "none")


def price(p):
    check(0 <= p <= 1, "Probability out of range")
    return UNIT - round(float(p) * 10**15) * 10**5


def witnesses(weights, stop=None):
    """Successive shortest alternating paths from free left slots to free right slots."""
    by = defaultdict(list)
    for (a, b), w in sorted(weights.items()):
        check(isinstance(w, int) and w >= 0, "Nonnegative integer costs")
        by[a].append(b)
    used = {}
    left = {}
    plans = [()]
    while stop is None or len(used) < stop:
        # A matched right slot has a single outgoing residual arc.
        cost = {a: 0 for a in by if a not in left}
        todo = deque(sorted(cost))
        queued = set(todo)
        best = {}
        pred = {}
        while todo:
            a = todo.popleft()
            queued.remove(a)
            for b in by[a]:
                if b in used and used[b] == a:
                    continue
                d = cost[a] + weights[a, b]
                if b in best and best[b] <= d:
                    continue
                best[b] = d
                pred[b] = a
                if b in used:
                    c = used[b]
                    cost[c] = d - weights[c, b]
                    if c not in queued:
                        todo.append(c)
                        queued.add(c)
        end = min(((w, b) for b, w in best.items() if b not in used), default=None)
        if end is None:
            break
        b = end[1]
        while True:
            a = pred[b]
            old = left.get(a)
            used[b] = a
            left[a] = b
            if old is None:
                break
            b = old
        plans.append(tuple(sorted(left.items())))
    return plans


def frozen(scores):
    check(
        all((p >= 0.5) == (2 * price(p) <= UNIT) for p in scores.values()),
        "Rounding changed screen",
    )
    return layers({e: price(p) for e, p in scores.items()})["frozen"]


def choices(scores, support):
    w = frozen(scores)
    costs = profile(w)
    cap = max(t for t, v in enumerate(costs) if v <= t * LIMIT)
    u = {key: price(support[key]) for key in w}
    lower = profile(u)
    routes = witnesses(w, cap)
    table = []
    check(len(routes) == cap + 1, "Missing witness")
    for k, selected in enumerate(routes):
        p = sum(w[e] for e in selected)
        h = sum(u[e] for e in selected)
        check(
            len(selected) == k and p == costs[k] <= LIMIT * k and lower[k] <= h,
            "Matching certificate",
        )
        table.append((p, lower[k], h))
    return routes, table, len(w)


def allocation(curves, guard):
    """Max total, then minimum direct loss, then proxy, then lexicographic quotas."""
    check(guard in ("none", "G", "H"), "Guard")
    names = sorted(curves)
    if guard == "none":
        return {s: len(curves[s]) - 1 for s in names}
    j = 1 if guard == "G" else 2
    # Individual feasibility does not imply feasibility of a sum after an
    # additional budget. Keep nondominated (direct loss, proxy) per cardinality.
    states = {0: [(0, 0, ())]}
    for name in names:
        candidates = defaultdict(list)
        for k, row in enumerate(curves[name]):
            check(
                0 <= row[0] <= k * LIMIT and 0 <= row[1] <= row[2] <= k * UNIT,
                "Invalid curve",
            )
            for t, block in states.items():
                for p, u, path in block:
                    candidates[t + k].append((p + row[0], u + row[j], (*path, k)))
        states = {}
        for n, block in candidates.items():
            good = []
            for rec in sorted(block):
                if not good or rec[1] < good[-1][1]:
                    good.append(rec)
            states[n] = good
    for t in sorted(states, reverse=True):
        for p, u, path in states[t]:
            if u <= t * LIMIT:
                check(p <= t * LIMIT and sum(path) == t, "Bad aggregate")
                return dict(zip(names, path, strict=True))
    raise ValueError("Missing empty allocation")
