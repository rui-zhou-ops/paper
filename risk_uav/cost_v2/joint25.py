"""25I. Exact integer matching, extension and fixed-set repair. No archived decisions changed."""

from bisect import bisect_right
from collections import Counter, defaultdict
from itertools import accumulate, product
from typing import NamedTuple

from capacity import LIMIT, UNIT, check, profile


class Option(NamedTuple):
    edits: int
    cost: int
    kept: int
    selected: int


def bitset(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def shrink(table):
    # At fixed volume smaller failure count with no more edits dominates.
    answer = {}
    best = {}
    for (t, j), v in sorted(table.items()):
        if t not in best or v.edits < best[t]:
            answer[t, j] = v
            best[t] = v.edits
    return answer


def combine(groups, cap):
    """Min edits for each (volume, failures) on the Pareto boundary."""
    acc = {(0, 0): (0, ())}
    for group in groups:
        nxt = {}
        for (t, b), (d, path) in acc.items():
            for (k, j), add in group.items():
                if b + j > cap:
                    continue
                key = t + k, b + j
                value = d + add
                if key not in nxt or value < nxt[key][0]:
                    nxt[key] = value, path + ((k, j),)
        best = {}
        acc = {}
        for (k, j), v in sorted(nxt.items()):
            if k not in best or v[0] < best[k]:
                best[k] = v[0]
                acc[k, j] = v
    return acc


def feasible(acc):
    chosen = {}
    for (t, j), (d, path) in acc.items():
        if t and 10 * j <= t:
            chosen[t] = min(chosen.get(t, (t + 1,)), (d, j, path))
    return chosen


def components(edges):
    incident = defaultdict(int)
    for i, e in enumerate(edges):
        for side in (0, 1):
            incident[side, e[side]] |= 1 << i
    adj = [incident[0, a] | incident[1, b] for a, b in edges]
    left = (1 << len(edges)) - 1
    while left:
        comp = 0
        todo = left & -left
        while todo:
            u = todo & -todo
            comp |= u
            todo = (todo | adj[u.bit_length() - 1]) & ~comp
        left &= ~comp
        yield comp, adj


def maximal(edges):
    """All inclusion-maximal matchings, factorized by conflict component."""

    def local(remaining, selected, whole, adj, covered):
        if not remaining:
            if covered == whole:
                yield selected
            return
        u = remaining & -remaining
        neighbors = adj[u.bit_length() - 1]
        yield from local(
            remaining & ~neighbors, selected | u, whole, adj, covered | neighbors
        )
        yield from local(remaining ^ u, selected, whole, adj, covered)

    parts = [list(local(comp, 0, comp, adj, 0)) for comp, adj in components(edges)]
    for pack in product(*parts):
        yield sum(pack)


def mask_prefix(order):
    return list(accumulate((1 << i for i in order), initial=0))


class Graph:
    def __init__(self, cost, bad):
        self.edges = sorted(cost)
        self.w = [cost[e] for e in self.edges]
        self.f = [int(bad[e]) for e in self.edges]
        check(
            all(isinstance(x, int) and 0 <= x <= UNIT for x in self.w)
            and set(self.f) <= {0, 1},
            "Input range",
        )
        degrees = [Counter(e[i] for e in self.edges) for i in (0, 1)]
        self.leaves = sum(
            1 << i
            for i, (u, v) in enumerate(self.edges)
            if min(degrees[0][u], degrees[1][v]) == 1
        )
        self.packs = list(maximal(self.edges))
        self.nu = max(m.bit_count() for m in self.packs)
        self.fmin = [
            min(
                max(0, t - sum(1 - self.f[i] for i in bitset(m)))
                for m in self.packs
                if m.bit_count() >= t
            )
            for t in range(self.nu + 1)
        ]
        check(self.fmin == profile(dict(zip(self.edges, self.f))), "Strict minimum")

    def failures(self, mask):
        return sum(self.f[i] for i in bitset(mask))

    def verify(self, t, j, v, relaxed=False):
        mask = v.kept if relaxed else v.selected
        n = mask.bit_count()
        check(
            all(len({self.edges[i][a] for i in bitset(mask)}) == n for a in (0, 1)),
            "Slot",
        )
        check(
            (relaxed or (t == n and v.kept & ~mask == 0))
            and t - v.kept.bit_count() == v.edits >= 0,
            "Counts",
        )
        actual = self.failures(mask)
        check(j == (max(actual, self.fmin[t]) if relaxed else actual), "Quota")
        check(sum(self.w[i] for i in bitset(v.kept)) == v.cost <= t * LIMIT, "Loss")

    def tables(self, cap):
        # Every matching extends to some maximal matching, possibly not maximum.
        exact, relaxed = {}, {}
        for m in self.packs:
            by = sorted(bitset(m), key=lambda i: (self.w[i], i))
            a, b = ([i for i in by if self.f[i] == s] for s in (0, 1))
            ma, mb = mask_prefix(a), mask_prefix(b)
            ca, cb = (
                [0] + list(accumulate(self.w[i] for i in group)) for group in (a, b)
            )
            for t in range(self.nu + 1):
                if self.fmin[t] > cap:
                    continue
                for r in range(min(len(b), t, cap) + 1):
                    left = t * LIMIT - cb[r]
                    if left < 0:
                        break
                    g = min(t - r, bisect_right(ca, left) - 1)
                    kept = ma[g] | mb[r]
                    d = t - g - r
                    cand = Option(d, ca[g] + cb[r], kept, 0)
                    key = t, max(r, self.fmin[t])
                    if key not in relaxed or cand < relaxed[key]:
                        relaxed[key] = cand
                    j = max(r, t - len(a))
                    if t <= len(by) and j <= cap:
                        val = Option(d, cand.cost, kept, ma[t - j] | mb[j])
                        if (t, j) not in exact or val < exact[t, j]:
                            exact[t, j] = val
        exact, relaxed = map(shrink, (exact, relaxed))
        for name, tab in enumerate((exact, relaxed)):
            for (t, j), v in tab.items():
                self.verify(t, j, v, bool(name))
        return exact, relaxed

    def fixed(self, t, keep):
        """Exact local min omissions by final failure count, even for internal edges."""
        check(
            keep.bit_count() <= t <= self.nu
            and any(keep & ~m == 0 for m in self.packs),
            "Invalid retention set",
        )
        choices = {}
        for m in self.packs:
            if m.bit_count() < t:
                continue
            # Seek the largest intersection at each attainable number of failures.
            sizes = [0, 0]
            wanted = [0, 0]
            for i in bitset(m):
                sizes[self.f[i]] += 1
                wanted[self.f[i]] += (keep >> i) & 1
            for b in range(max(0, t - sizes[0]), min(sizes[1], t) + 1):
                h = keep.bit_count() - min(b, wanted[1]) - min(t - b, wanted[0])
                choices[b] = min(choices.get(b, t + 1), h)
        return choices

    def leaf_scores(self, t, keep):
        """Three scalar flow values m, h, z via nonnegative integer costs."""
        check(
            not keep & ~self.leaves and keep.bit_count() <= t <= self.nu,
            "Requires leaf edges",
        )
        q = keep.bit_count()
        check(
            all(len({self.edges[i][a] for i in bitset(keep)}) == q for a in (0, 1)),
            "Incompatible",
        )

        def value(x, y):
            return profile(
                {
                    e: x * (1 - ((keep >> i) & 1)) + y * self.f[i]
                    for i, e in enumerate(self.edges)
                }
            )[t] - x * (t - q)

        h = value(t + 1, 1)
        z = value(t + 1, t + 2) - (t + 1) * h
        m = self.fmin[t]
        check(0 <= m <= z <= h <= t, "Leaf scores")
        return m, h, z


def repair(scores, quota):
    m, h, z = scores
    if quota < m:
        return None
    return max(0, h - quota) + max(0, z - quota)


def fixed_batch(graphs, targets, kept):
    local = [g.fixed(t, r) for g, t, r in zip(graphs, targets, kept, strict=True)]
    states = {0: 0}
    for group in local:
        new = {}
        for j, d in group.items():
            for b, c in states.items():
                new[j + b] = min(new.get(j + b, c + d), c + d)
        states = new
    scores = None
    if all(not r & ~g.leaves for r, g in zip(kept, graphs)):
        values = [g.leaf_scores(t, r) for g, t, r in zip(graphs, targets, kept)]
        scores = tuple(map(sum, zip(*values)))
        best = None
        for b in range(sum(targets) + 1):
            if b in states:
                best = min(best, states[b]) if best is not None else states[b]
            check(best == repair(scores, b), "Exchange theorem")
    return states, scores
