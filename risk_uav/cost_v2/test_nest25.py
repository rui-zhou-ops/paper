"""25M. Constructed cases here are algorithm checks only, never study outcomes."""

import unittest
from fractions import Fraction
from itertools import combinations, product
from random import Random

from capacity import LIMIT, UNIT
from nest25_core import (
    ARMS,
    cap,
    nested,
    optimum,
    pack,
    project,
    slot_thresholds,
    threshold,
    unlock,
)


def brute(a, b):
    ans = {0: Fraction(0)}
    for k in range(1, 1 + len({x for x, _ in a})):
        for path in combinations(a, k):
            if len({i for i, _ in path}) != k or len({j for _, j in path}) != k:
                continue
            excess = sum(a[e] for e in path) - LIMIT * k
            gain = sum(a[e] - b[e] for e in path)
            if excess > gain:
                continue
            t = Fraction(0) if excess <= 0 else Fraction(excess, gain)
            ans[k] = min(t, ans.get(k, 1))
    return ans


class Math(unittest.TestCase):
    def test_factorization(self):
        for q, r, d in product([Fraction(i, 4) for i in range(5)], repeat=3):
            c, y, p = nested(q, r, d)
            self.assertTrue(0 <= p <= y <= c <= 1)
            self.assertEqual(1 - p, 1 - q + q * (1 - r) + q * r * (1 - d))
        with self.assertRaises(ValueError):
            nested(0, 1.1, 1)

    def test_projection(self):
        for u in product([Fraction(i, 5) for i in range(6)], repeat=3):
            v = project(u)
            self.assertTrue(1 >= v[0] >= v[1] >= v[2] >= 0 and v[2] <= u[2])
            self.assertEqual(project(v), v)
            # Four extreme points suffice for the projection variational inequality.
            for j in range(4):
                self.assertLessEqual(
                    sum((u[i] - v[i]) * (int(i < j) - v[i]) for i in range(3)), 0
                )

    def test_single_coordinate(self):
        v = project((0.4, 0.6, 0.9))
        self.assertLess(v[2], 0.9)

    def test_bridge_reopens(self):
        vals = {
            (1, 2): (0.10, 0.52, 0.55),
            (2, 3): (0.70, 0.62, 0.58),
            (1, 3): (0.97, 0.96, 0.95),
        }
        a = pack({k: v[-1] for k, v in vals.items()})["frozen"]
        b = pack({k: project(v)[-1] for k, v in vals.items()})["frozen"]
        self.assertEqual(optimum(a)[0], ())
        self.assertEqual(optimum(b)[0], ((1, 3),))

    def test_threshold_bruteforce(self):
        rng = Random(2513)
        for _ in range(150):
            a = {
                e: rng.randrange(101) * (UNIT // 100)
                for e in product(range(3), range(3))
                if rng.random() < 0.7
            }
            b = {e: (x * rng.randrange(11)) // 10 for e, x in a.items()}
            truth = brute(a, b)
            self.assertEqual(
                slot_thresholds(a, b), [truth[k] for k in range(1, len(truth))]
            )
            for k in range(5):
                self.assertEqual(threshold(a, b, k), truth.get(k))

    def test_exchange_needed(self):
        a = {(0, 1): 0, (0, 2): LIMIT * 2, (1, 1): LIMIT * 2}
        b = dict.fromkeys(a, 0)
        self.assertEqual(threshold(a, b, 2), Fraction(1, 2))
        self.assertEqual(threshold(a, b, 3), None)

    def test_flat_tie_at_budget(self):
        # At t=1 a changing edge ties a constant edge that was always feasible.
        a = {(0, 1): 2 * LIMIT, (0, 2): LIMIT}
        b = dict.fromkeys(a, LIMIT)
        self.assertEqual(threshold(a, b, 1), 0)
        self.assertEqual(slot_thresholds(a, b), [0])

    def test_constant_loss(self):
        a = {(1, 2): LIMIT}
        self.assertEqual(threshold(a, a, 1), 0)
        b = {(1, 2): LIMIT + 1}
        self.assertIsNone(threshold(b, b, 1))
        self.assertEqual(threshold(b, a, 1), 1)
        self.assertEqual(cap([0, LIMIT, 3 * LIMIT]), 1)
        with self.assertRaises(ValueError):
            threshold(a, b, 1)

    def test_multi_video(self):
        rng = Random(213)
        for _ in range(100):
            ts = [
                sorted(Fraction(rng.randrange(6), 5) for _ in range(rng.randrange(5)))
                for _ in range(3)
            ]
            pairs = [(i, t) for i, v in enumerate(ts) for t in v]
            truth = {}
            for counts in product(*(range(len(v) + 1) for v in ts)):
                k = sum(counts)
                t = max([0] + [v[j - 1] for v, j in zip(ts, counts, strict=True) if j])
                truth[k] = min(t, truth.get(k, 1))
            for k in range(1, len(pairs) + 2):
                result = unlock(pairs, k)
                self.assertEqual(result["required"], str(truth.get(k, "")))
                self.assertEqual(result["deficit"], max(0, k - len(pairs)))

    def test_factorial(self):
        self.assertEqual(len(ARMS), 12)
        self.assertEqual(len(set(ARMS)), 12)
        self.assertIn("CST", ARMS)


class Data(unittest.TestCase):
    def test_risk_sets(self):
        import pandas as pd

        from nest25_fit import tasks

        v = pd.DataFrame(
            {
                "audit": ["unknown", "wrong", "correct", "correct"],
                "direct": [False, False, True, False],
                "strict_ok": [False, False, True, True],
                "skipped": [False, False, False, True],
            }
        )
        y = tasks(v)
        self.assertEqual(list(y["r"].index), [1, 2, 3])
        self.assertEqual(list(y["d"].index), [2, 3])
        self.assertEqual(list(y["d"]), [True, False])
        v.loc[0, "direct"] = True
        with self.assertRaises(ValueError):
            tasks(v)

    def test_combine(self):
        import pandas as pd

        from nest25_fit import combine

        v = pd.DataFrame([[0.6, 0.8, 0.9, 0.7, 0.5]], columns=list("qyprd"))
        self.assertAlmostEqual(combine(v, "", "C")[0, 2], 0.21)
        self.assertAlmostEqual(combine(v, "", "P")[0, 2], 2.3 / 3)
        self.assertEqual(combine(v, "", "A")[0, 2], 0.9)

    def test_training_exclusion(self):
        import pandas as pd

        from nest25_fit import raw

        with self.assertRaisesRegex(ValueError, "Training overlap"):
            raw(pd.DataFrame({"seq": ["x", "x"], "node": [19, 20]}), (19,), ("",))

    def test_freeze_rejects_labels(self):
        import pandas as pd

        from nest25_freeze import validate

        with self.assertRaisesRegex(ValueError, "Unapproved fields"):
            validate(pd.DataFrame(columns=["direct"]), pd.DataFrame(), None)

    def test_nested_join(self):
        import pandas as pd

        from select25_fit import join_inner

        v = pd.DataFrame({"node": [19, 20, 21, 22]})
        b = {(19, 20): v, (19, 21): v, (20, 21): v}
        out = join_inner(v, (19, 20, 21), b)
        self.assertEqual(out.node.tolist(), [19, 20, 21])
        with self.assertRaises(ValueError):
            join_inner(v, (19, 19), {(19,): v, (): v})


if __name__ == "__main__":
    unittest.main()
