"""Independent tree DP for 25I. Distinguishes occupied/free roots, no maximal enumeration."""

from collections import defaultdict
from capacity import LIMIT, check
from joint25 import Option, shrink


def tree_check(graph, cap, exact, relaxed):
    adj = defaultdict(list)
    for i, (a, b) in enumerate(graph.edges):
        x, y = (0, a), (1, b)
        adj[x].append((y, i))
        adj[y].append((x, i))

    zero = {(0, 0, 0): 0}
    bound = graph.nu * LIMIT

    def join(one, two, result, edge=None):
        # key = selected, failures, edits. An edited edge still consumes a slot and its label.
        offset = int(edge is not None)
        price = 0 if not offset else graph.w[edge]
        failure = 0 if not offset else graph.f[edge]
        for (k, b, d), w in one.items():
            for (t, r, z), v in two.items():
                j = b + r + failure
                if j > cap:
                    continue
                val = w + v
                key = (k + t + offset, j, d + z)
                if val + price <= bound and val + price < result.get(key, bound + 1):
                    result[key] = val + price
                if offset:
                    key = (k + t + 1, j, d + z + 1)
                    if val <= bound and val < result.get(key, bound + 1):
                        result[key] = val

    seen = set()

    def visit(x, parent):
        check(x not in seen, "Not a forest")
        seen.add(x)
        free, any_root = zero, zero
        for y, i in adj[x]:
            if y == parent:
                continue
            child, all_child = visit(y, x)
            next_free = {}
            join(free, all_child, next_free)
            nxt = {}
            join(any_root, all_child, nxt)
            join(free, child, nxt, i)
            free, any_root = next_free, nxt
        return free, any_root

    forest = zero
    for root in adj:
        if root in seen:
            continue
        nxt = {}
        join(forest, visit(root, None)[1], nxt)
        forest = nxt
    ans, lo = {}, {}

    def add(tab, k, j, d, v):
        key = k, j
        candidate = Option(d, v, 0, 0)
        if candidate < tab.get(key, Option(k + 1, 0, 0, 0)):
            tab[key] = candidate

    for (k, j, d), v in forest.items():
        if v <= k * LIMIT:
            add(ans, k, j, d, v)
        if d == 0:
            for t in range(max(k, (v + LIMIT - 1) // LIMIT), graph.nu + 1):
                if graph.fmin[t] <= cap:
                    add(lo, t, max(j, graph.fmin[t]), t - k, v)
    for tab, expected in ((ans, exact), (lo, relaxed)):
        check(
            {k: v[:2] for k, v in shrink(tab).items()}
            == {k: v[:2] for k, v in expected.items()},
            "Independent DP mismatch",
        )
    return len(forest)
