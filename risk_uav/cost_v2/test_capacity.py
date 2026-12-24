"""Node 25A tests. Public by default. Optional off-line check on all frozen edges."""

from collections import defaultdict
from fractions import Fraction
from itertools import combinations, product
import os
from pathlib import Path
import unittest

from capacity import (
    LIMIT,
    NAMES,
    PUBLIC,
    RESULTS,
    UNIT,
    attainable,
    capacity,
    cells,
    frontier,
    layers,
    profile,
    read,
    support,
    ticks,
)
from capacity_audit import analyze
from capacity_distance import compute, distance


def all_sets(edges):
    ordered = list(edges)
    for k in range(len(ordered) + 1):
        for choice in combinations(ordered, k):
            if all(len({e[side] for e in choice}) == k for side in (0, 1)):
                yield choice


def components(edges):
    """Conflict components on the two copies of a track, ignoring all scores."""
    links = defaultdict(set)
    for edge in edges:
        for slot in enumerate(edge):
            links[slot].add(edge)
    unseen = set(edges)
    while unseen:
        part = set()
        todo = [unseen.pop()]
        while todo:
            e = todo.pop()
            part.add(e)
            for slot in enumerate(e):
                new = links[slot] & unseen
                todo.extend(new)
                unseen.difference_update(new)
        yield part


def component_dp(cost, good):
    """No credit pruning. Enumerate matchings locally, then min-plus convolution."""
    dp = {(0, 0): 0}
    for part in components(cost):
        if len(part) > 14:
            raise ValueError(
                "Enumeration only intended for the small frozen components"
            )
        nxt = {}
        for choice in all_sets(part):
            loss = sum(cost[e] for e in choice)
            fail = sum(not good[e] for e in choice)
            for (k, j), w in dp.items():
                key = (k + len(choice), j + fail)
                nxt[key] = min(nxt.get(key, w + loss), w + loss)
        dp = nxt
    return dp


class MathTests(unittest.TestCase):
    def test_all_2_by_3(self):
        edges = list(product(range(2), range(3)))
        for values in product((None, 0, 2, 7), repeat=len(edges)):
            cost = {e: x for e, x in zip(edges, values) if x is not None}
            answer = {}
            for subset in all_sets(cost):
                val = sum(cost[e] for e in subset)
                k = len(subset)
                answer[k] = min(val, answer.get(k, val))
            self.assertEqual(profile(cost), [answer[k] for k in range(len(answer))])

    def test_reroute_and_chain(self):
        self.assertEqual(profile({(1, 3): 1, (1, 4): 2, (2, 3): 2}), [0, 1, 4])
        self.assertEqual(profile({(1, 2): 0, (2, 3): 0}), [0, 0, 0])
        self.assertEqual(
            profile({(1, 3): 0, (1, 4): UNIT, (2, 3): UNIT}), [0, 0, 2 * UNIT]
        )

    def test_bridge_precomputed(self):
        loss = {(i, j): UNIT // 2 for i in range(4) for j in range(i + 1, 4)}
        self.assertEqual(set(layers(loss)["frozen"]), {(0, 1), (1, 2), (2, 3)})
        self.assertFalse(layers({(0, 1): UNIT // 2 + 1})["screen"])

    def test_exact_boundary(self):
        self.assertEqual(ticks("0.90000000000000000001"), 9 * LIMIT + 1)
        with self.assertRaises(ValueError):
            ticks("1e-21")
        self.assertEqual(capacity([0]), 0)
        self.assertEqual(capacity([0, LIMIT, 2 * LIMIT, 3 * LIMIT + 1]), 2)
        self.assertEqual(capacity([0, LIMIT + 1]), 0)
        self.assertEqual(capacity([0] * 10 + [1], 1), 10)

    def test_multivideo_order_statistics(self):
        curves = [[0, 1, 3, 10], [0], [0, 2, 4, 6], [0, 2, 5]]
        worst, pooled = frontier(curves)
        choices = defaultdict(list)
        for ks in product(*(range(len(c)) for c in curves)):
            if sum(ks):
                vals = [(c[k], k) for c, k in zip(curves, ks) if k]
                choices[sum(ks)].append(
                    (max(Fraction(v, k) for v, k in vals), sum(v for v, _ in vals))
                )
        for k, options in choices.items():
            self.assertEqual(worst[k - 1], min(x for x, _ in options))
            self.assertEqual(pooled[k], min(y for _, y in options))
        with self.assertRaises(ValueError):
            frontier([[0, 2, 3]])

    def test_support_and_joint(self):
        a = {(i, i + 1): w for i, w in enumerate((0, LIMIT, 2 * LIMIT, 2 * LIMIT + 1))}
        b = {(2, 5): LIMIT, (2, 6): LIMIT + 1}
        for flags in product((False, True), repeat=6):
            tables, truth = [], []
            for cost, labels in ((a, flags[:4]), (b, flags[4:])):
                good = dict(zip(cost, labels))
                tables.append(cells(support(cost)[1], good))
                truth.append(
                    [
                        (len(s), sum(not good[e] for e in s))
                        for s in all_sets(cost)
                        if sum(cost[e] for e in s) <= len(s) * LIMIT
                    ]
                )
            self.assertEqual(
                attainable(tables),
                {(k + n, j + m) for (k, j), (n, m) in product(*truth)},
            )
        with self.assertRaises(ValueError):
            cells({(1, 2): 1, (1, 3): 2}, {})

    def test_component_oracle(self):
        cost = {(1, 3): 1, (1, 4): 2, (2, 3): 2, (3, 5): 3, (4, 7): 5}
        good = {e: v % 2 == 0 for e, v in cost.items()}
        truth = {}
        for s in all_sets(cost):
            key = (len(s), sum(not good[e] for e in s))
            w = sum(cost[e] for e in s)
            truth[key] = min(w, truth.get(key, w))
        self.assertEqual(component_dp(cost, good), truth)

    def test_perturbation_brackets(self):
        # Exact fixed-graph changes by independently dropping the most expensive
        # costs of each matching until the desired budget is met.
        pairs = list(product(range(2), range(2)))
        for values in product((None, LIMIT, 2 * LIMIT, 4 * LIMIT), repeat=4):
            cost = {e: x for e, x in zip(pairs, values) if x is not None}
            curve = profile(cost)
            for t in range(1, len(curve)):
                optimum = min(
                    d
                    for s in all_sets(cost)
                    if len(s) == t
                    for d in range(t + 1)
                    if sum(sorted(cost[e] for e in s)[: t - d]) <= t * LIMIT
                )
                self.assertLessEqual(distance([curve], t, construct=False)[0], optimum)
                self.assertGreaterEqual(
                    distance([curve], t, construct=True)[0], optimum
                )
        self.assertIsNone(distance([[0]], 1, construct=True))
        self.assertEqual(distance([[0]], 1, construct=False)[0], 1)


class ResultsTests(unittest.TestCase):
    def test_distance_release(self):
        out = compute()
        for name, data in out.items():
            self.assertEqual(
                read(PUBLIC / "distance" / (name + ".csv")),
                [{k: str(v) for k, v in row.items()} for row in data],
            )
        self.assertEqual(
            [(r["video_lower"], r["video_upper"]) for r in out["bounds"]],
            [(25, 25), (25, 25), (23, 23), (23, 23)],
        )

    def test_release(self):
        out = analyze(PUBLIC / "profiles")
        for name, data in out.items():
            self.assertEqual(
                read(PUBLIC / "analysis" / (name + ".csv")),
                [{k: str(v) for k, v in row.items()} for row in data],
            )
        self.assertEqual(
            [
                (r["target"], r["capacity"], r["free_k"], r["joint_max"])
                for r in out["boundary"]
            ],
            [(73, 14, 16, 13), (87, 19, 22, 17)],
        )

    @unittest.skipUnless(
        os.environ.get("CAPACITY_LOCAL_ROOT"), "Optional archive verification"
    )
    def test_independent_component_enumeration(self):
        from capacity_build import graphs, endpoint_labels
        from reliability_source import Checked

        base = Path(os.environ["CAPACITY_LOCAL_ROOT"])
        published = read(PUBLIC / "profiles/curves.csv")
        classified = read(PUBLIC / "profiles/cells.csv")
        for node in (24, 25):
            root, public = base / f"node{node}", RESULTS / NAMES[node]
            roster, loss, identity = graphs(root, public)
            with Checked(
                root,
                manifest_path=public / "members.csv",
                videos={s: r.frames for s, r in roster.items()},
            ) as reader:
                for s, r in roster.items():
                    # Independent direct check of the two-edge predicate.
                    screen = {e: w for e, w in loss[s].items() if w <= UNIT // 2}
                    v = {
                        (i, j): w
                        for (i, j), w in screen.items()
                        if not any(a == i and (h, j) in screen for a, h in screen)
                    }
                    good, direct = endpoint_labels(root, r, reader, v)
                    optimum = component_dp(v, good)
                    id_opt = component_dp({e: identity[s][e] for e in v}, direct)
                    rows = [
                        z for z in published if z["seq"] == s and z["stage"] == "frozen"
                    ]
                    self.assertEqual(len(rows) - 1, max(k for k, b in optimum))
                    for row in rows:
                        k = int(row["k"])
                        for ref, ckey, bkey in (
                            (optimum, "pred_ticks", "strict_min"),
                            (id_opt, "identity_ticks", "direct_min"),
                        ):
                            entries = [(w, b) for (n, b), w in ref.items() if n == k]
                            self.assertEqual(min(w for w, _ in entries), int(row[ckey]))
                            self.assertEqual(min(b for _, b in entries), int(row[bkey]))
                    got = {(k, b): w for (k, b), w in optimum.items() if w <= k * LIMIT}
                    expected = {
                        (int(z["k"]), int(z["strict_fail"])): int(z["pred_ticks"])
                        for z in classified
                        if z["seq"] == s and int(z["pred_ticks"]) <= int(z["k"]) * LIMIT
                    }
                    self.assertEqual(got, expected)


if __name__ == "__main__":
    unittest.main()
