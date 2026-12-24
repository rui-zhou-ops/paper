"""25I mathematical regression tests. No simulated human responses."""

from fractions import Fraction
from itertools import product
import unittest

from capacity import LIMIT, UNIT, read
from joint25 import Graph, bitset, combine, feasible, fixed_batch, repair
from joint25_audit import DEST, load, derive, checked
from joint25_tree import tree_check
from joint25_residual import residual, per_video, across, replay


def matchings(g):
    # Independent enumeration. No maximal-extension argument.
    for m in range(1 << len(g.edges)):
        p = [g.edges[i] for i in bitset(m)]
        if all(len({e[s] for e in p}) == len(p) for s in (0, 1)):
            yield m


def brute(g, cap):
    match = list(matchings(g))
    nu = max(m.bit_count() for m in match)
    minima = [
        min(g.failures(m) for m in match if m.bit_count() == k) for k in range(nu + 1)
    ]
    ans = [{}, {}]
    for k in range(nu + 1):
        for m in match:
            for keep in match:
                d = k - keep.bit_count()
                if d < 0:
                    continue
                w = sum(g.w[i] for i in bitset(keep))
                if w > k * LIMIT:
                    continue
                for i in range(2):
                    if not i and (m.bit_count() != k or keep & ~m):
                        continue
                    j = max(g.failures(keep), minima[k]) if i else g.failures(m)
                    for b in range(j, cap + 1):
                        ans[i][k, b] = min(ans[i].get((k, b), k + 1), d)
    return ans


def table(tab, cap):
    out = {}
    for (t, b), v in tab.items():
        for j in range(b, cap + 1):
            out[t, j] = min(out.get((t, j), t + 1), v.edits)
    return out


def path_example(alternate=False):
    # A 3-edge path and two independent failures, padded with 17 certain passes.
    sides = {(0, 0), (1, 1)}
    pad = {(i, i) for i in range(4, 21)}
    outside = {(2, 2), (3, 3), (1, 0)}
    cost = {
        e: LIMIT if e in sides | pad or alternate else 5 * LIMIT
        for e in sides | pad | outside
    }
    bad = {e: int(e in sides | {(2, 2), (3, 3)}) for e in cost}
    g = Graph(cost, bad)
    keep = sum(1 << i for i, e in enumerate(g.edges) if e in sides | pad)
    return g, keep


class Exact(unittest.TestCase):
    def test_all_two_by_two(self):
        edges = list(product(range(2), repeat=2))
        for vals in product(range(7), repeat=4):
            data = {e: v - 1 for e, v in zip(edges, vals) if v}
            g = Graph(
                {e: (x % 3) * LIMIT for e, x in data.items()},
                {e: x // 3 for e, x in data.items()},
            )
            self.assertEqual([table(t, 2) for t in g.tables(2)], brute(g, 2))

    def test_two_by_three_leaf_formula(self):
        edges = list(product(range(2), range(3)))
        for vals in product(range(3), repeat=6):
            data = {e: v - 1 for e, v in zip(edges, vals) if v}
            g = Graph({e: LIMIT for e in data}, data)
            choices = list(matchings(g))
            for r in choices:
                if r & ~g.leaves:
                    continue
                for t in range(r.bit_count(), g.nu + 1):
                    scores = g.leaf_scores(t, r)
                    for b in range(t + 1):
                        brute_min = min(
                            (
                                (r & ~m).bit_count()
                                for m in choices
                                if m.bit_count() == t and g.failures(m) <= b
                            ),
                            default=None,
                        )
                        self.assertEqual(repair(scores, b), brute_min)

    def test_double_and_joint_gap(self):
        g, r = path_example()
        self.assertEqual(g.leaf_scores(20, r), (2, 3, 3))
        self.assertEqual(repair((2, 3, 3), 1), None)
        self.assertEqual(repair((2, 3, 3), 2), 2)
        x, y = g.tables(2)
        self.assertEqual((table(x, 2)[20, 2], table(y, 2)[20, 2]), (3, 1))
        tree_check(g, 2, x, y)
        # Every integer budget along a nontrivial segment is witnessed.
        states, s = fixed_batch([g] * 3, [20] * 3, [r] * 3)
        self.assertEqual(s, (6, 9, 9))
        self.assertEqual([states[b] for b in range(6, 10)], [6, 4, 2, 0])
        for tab, expected in ((x, 9), (y, 3)):
            # Recompute local tables with the WHOLE quota available.
            a, b = g.tables(6)
            group = {p: v.edits for p, v in (a if tab is x else b).items()}
            self.assertEqual(feasible(combine([group] * 3, 6))[60][0], expected)

    def test_local_omission_not_global_gap(self):
        g, r = path_example(True)
        self.assertEqual(repair(g.leaf_scores(20, r), 2), 2)
        self.assertEqual([table(t, 2)[20, 2] for t in g.tables(2)], [0, 0])

    def test_internal_edge_and_cycle(self):
        cost = {(0, 0): 0, (1, 0): 0, (1, 1): 0}
        g = Graph(cost, cost)
        middle = 1 << g.edges.index((1, 0))
        self.assertEqual(g.fixed(2, middle), {0: 1})
        with self.assertRaises(ValueError):
            g.leaf_scores(2, middle)
        cost[0, 1] = 0
        g = Graph(cost, cost)
        with self.assertRaises(ValueError):
            tree_check(g, 2, *g.tables(2))

    def test_at_least_is_not_exact(self):
        cost = {(i, i): LIMIT for i in range(9)}
        cost[0, 0] += LIMIT // 2
        cost[9, 9] = 0
        g = Graph(cost, {e: e == (9, 9) for e in cost})
        tab = {k: v.edits for k, v in g.tables(1)[0].items()}
        front = feasible(combine([tab], 1))
        self.assertEqual((front[9][0], front[10][0]), (1, 0))

    def test_floor_threshold_by_subsets(self):
        for vals in product((0, 1, 8, 10, 13, 36), repeat=4):
            w = sorted(i * UNIT // 100 for i in vals)
            d, cut = residual(w, 0)
            for c in (0, UNIT // 100, UNIT // 20, LIMIT, cut, cut + 1):
                if c > LIMIT:
                    continue
                best = min(
                    m.bit_count()
                    for m in range(16)
                    if sum(min(x, c) if m >> i & 1 else x for i, x in enumerate(w))
                    <= 4 * LIMIT
                )
                self.assertEqual(best, residual(w, c)[0])
                self.assertEqual(best == d, c <= cut)

    def test_floor_frontier_by_direct_edits(self):
        # Independently enumerate every feasible (selected, edited) pair, including ties.
        for bits in product((0, 1), repeat=5):
            edges = [(0, 0), (1, 0), (1, 1), (2, 2), (3, 2)]
            g = Graph(
                dict(zip(edges, [UNIT * x // 100 for x in (5, 11, 16, 23, 8)])),
                dict(zip(edges, bits)),
            )
            rows = per_video(g, 3)
            for t in range(g.nu + 1):
                for b in range(t + 1):
                    plans = [
                        m
                        for m in matchings(g)
                        if m.bit_count() == t and g.failures(m) <= b
                    ]
                    states = [r for r in rows if r["t"] == t and r["j"] <= b]
                    self.assertEqual(bool(plans), bool(states))
                    if not plans:
                        continue
                    d = min(r["d0"] for r in states)
                    cut = max(
                        Fraction(r["c_num"], r["c_den"]) for r in states if r["d0"] == d
                    )
                    for c in (0, UNIT // 100, UNIT // 20, LIMIT, cut, cut + 1):
                        if c > LIMIT:
                            continue
                        best = t + 1
                        for m in plans:
                            for edit in range(1 << len(edges)):
                                if edit & ~m:
                                    continue
                                loss = sum(
                                    min(g.w[i], c) if (edit >> i) & 1 else g.w[i]
                                    for i in bitset(m)
                                )
                                if loss <= t * LIMIT:
                                    best = min(best, edit.bit_count())
                        self.assertEqual(best == d, c <= cut)
                        for level in (0, 1, 5, 10):
                            if c == level * UNIT // 100:
                                self.assertEqual(
                                    best, min(r["d" + str(level)] for r in states)
                                )

    def test_floor_frontier_with_conflicts(self):
        for alt in (True, False):
            g, r = path_example(alt)
            rows = per_video(g, 2)
            for row in rows:
                row["crit"] = Fraction(row["c_num"], row["c_den"])
            for level in (0, 1, 5, 10):
                d, _ = across([rows], level, 20)[20]
                # Every feasible 20-set contains all 17 padding links,
                # the middle link and two disjoint high-cost failures.
                self.assertEqual(d, 0 if alt else 3)

    def test_public_aggregates_and_tampering(self):
        inputs = load(DEST)
        outputs = derive(inputs)
        checked(DEST, outputs)
        self.assertEqual([r["joint"] for r in outputs["comparison"]], [26, 23])
        self.assertEqual(len(outputs["frontier"]), 431)
        inputs["witness"][0]["kept_loss_ticks"] = 10**25
        with self.assertRaises(ValueError):
            derive(inputs)

    def test_public_sensitivity(self):
        directory = DEST / "sensitivity"
        checked(directory, dict(summary=replay(read(directory / "states.csv"))))


if __name__ == "__main__":
    unittest.main()
