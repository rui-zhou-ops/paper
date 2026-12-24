"""Node 25A. Integer cost profiles for the frozen, time-directed link graphs."""

from collections import defaultdict
from fractions import Fraction
from heapq import heappop, heappush
from itertools import accumulate, pairwise
from pathlib import Path
import csv

UNIT = 10**20  # Exact for all archived decimal probabilities, checked at ingestion.
LIMIT = UNIT // 10
RESULTS = Path(__file__).resolve().parent / "results"
PUBLIC = RESULTS / "capacity"
NAMES = {23: "netcost", 24: "holdout", 25: "expanded"}
STAGES = ("eligible", "screen", "frozen")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_new(folder, tables):
    folder.mkdir(parents=True, exist_ok=False)
    for name, rows in tables.items():
        with (folder / f"{name}.csv").open("x", encoding="ascii", newline="") as f:
            out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            out.writeheader()
            out.writerows(rows)


def ticks(p):
    value = Fraction(p) * UNIT
    check(0 <= value <= UNIT and value.denominator == 1, "Inexact probability")
    return int(value)


def layers(loss):
    """A two-hop bridge must be evaluated before any shortcut is deleted."""
    nxt = defaultdict(set)
    screen = {}
    for (i, j), cost in loss.items():
        if 2 * cost <= UNIT:
            nxt[i].add(j)
            screen[i, j] = cost
    frozen = {
        (i, j): w
        for (i, j), w in screen.items()
        if not any(j in nxt.get(h, ()) for h in nxt[i])
    }
    return dict(eligible=loss, screen=screen, frozen=frozen)


def profile(edges):
    """Minimum integer cost at EVERY cardinality via successive augmentations.

    edges[(outgoing_track, incoming_track)] = nonnegative cost. The two
    copies of a track are distinct. Residual reverse arcs permit reassignment.
    """
    left = {i: n for n, i in enumerate(sorted({i for i, _ in edges}), 2)}
    right = {j: n for n, j in enumerate(sorted({j for _, j in edges}), 2 + len(left))}
    graph = [[] for _ in range(len(left) + len(right) + 2)]
    source, sink = 0, 1

    def arc(i, j, w):
        f = [j, w, len(graph[j]), True]
        b = [i, -w, len(graph[i]), False]
        graph[i].append(f)
        graph[j].append(b)

    for u in left.values():
        arc(source, u, 0)
    for v in right.values():
        arc(v, sink, 0)
    for (i, j), w in edges.items():
        check(isinstance(w, int) and w >= 0, "Expected nonnegative integer cost")
        arc(left[i], right[j], w)

    potential = [0] * len(graph)
    optimum = [0]
    while True:
        dist = [None] * len(graph)
        prev = [None] * len(graph)
        dist[source] = 0
        todo = [(0, source)]
        while todo:
            d, u = heappop(todo)
            if dist[u] != d:
                continue
            for idx, (v, w, _, free) in enumerate(graph[u]):
                if not free:
                    continue
                cost = w + potential[u] - potential[v]
                check(cost >= 0, "Negative reduced cost")
                if dist[v] is None or d + cost < dist[v]:
                    dist[v] = d + cost
                    prev[v] = (u, idx)
                    heappush(todo, (dist[v], v))
        if dist[sink] is None:
            return optimum
        # A common maximum increment on unreachable vertices maintains
        # nonnegative reduced costs even on arcs entering reachable vertices.
        maximum = max(d for d in dist if d is not None)
        for i, d in enumerate(dist):
            potential[i] += d if d is not None else maximum
        v = sink
        while v != source:
            u, idx = prev[v]
            edge = graph[u][idx]
            edge[3] = False
            graph[v][edge[2]][3] = True
            v = u
        optimum.append(optimum[-1] + potential[sink] - potential[source])


def differences(values):
    return [b - a for a, b in pairwise(values)]


def frontier(curves):
    """Minimum worst active-video mean at each batch volume, then pooled cost."""
    avgs, marginal = [], []
    for c in curves:
        delta = differences(c)
        check(
            c[0] == 0 and delta == sorted(delta) and min(delta, default=0) >= 0,
            "Nonconvex matching profile",
        )
        marginal.extend(delta)
        avgs.extend(Fraction(v, k) for k, v in enumerate(c) if k)
    return sorted(avgs), list(accumulate(sorted(marginal), initial=0))


def capacity(c, scale=UNIT):
    """Zero means abstention. No empirical risk is assigned to the empty set."""
    return max(k for k, total in enumerate(c) if 10 * total <= k * scale)


def support(loss):
    """Necessary per-edge bound. Reduction to two sorted lists needs no conflicts."""
    credit = sum(max(0, LIMIT - w) for w in loss.values())
    possible = {e: w for e, w in loss.items() if w <= LIMIT + credit}
    return credit, possible


def cells(possible, good):
    """Minimum predicted loss given exact counts of strict passes and failures."""
    for side in (0, 1):
        check(
            len({e[side] for e in possible}) == len(possible),
            "Conflicting surviving edges: two-list certificate unavailable",
        )
    prefixes = [
        list(
            accumulate(
                sorted(w for e, w in possible.items() if good[e] == flag), initial=0
            )
        )
        for flag in (True, False)
    ]
    return {
        (a + b, b): x + y
        for a, x in enumerate(prefixes[0])
        for b, y in enumerate(prefixes[1])
    }


def attainable(tables):
    """Minkowski sum of feasible (total, strict failures) for independent videos."""
    states = {(0, 0)}
    for t in tables:
        local = [(k, j) for (k, j), w in t.items() if w <= k * LIMIT]
        states = {(n + k, m + j) for n, m in states for k, j in local}
    return states
