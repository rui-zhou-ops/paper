"""25L. Exact finite counterexamples, exhaustive checks and information separation."""

import unittest
from importlib.util import find_spec
from itertools import product
from random import Random

from capacity import LIMIT, UNIT, profile
from select25_joint import exact
from select25_opt import ARMS, MODELS, allocation, choices, frozen, spec, witnesses

A = UNIT // 100


class Exact(unittest.TestCase):
    def test_all_binary_3x3(self):
        slots = list(product(range(3), repeat=2))
        for mask in range(512):
            w = {e: (j * 5 + mask) % 7 for j, e in enumerate(slots) if mask >> j & 1}
            plans = witnesses(w)
            self.assertEqual(profile(w), [sum(w[e] for e in z) for z in plans])
            for k, z in enumerate(plans):
                self.assertEqual(len({i for i, _ in z}), k)
                self.assertEqual(len({j for _, j in z}), k)

    def test_small_joint(self):
        rng = Random(2512)
        slots = list(product(range(3), repeat=2))
        for _ in range(100):
            edges = rng.sample(slots, rng.randint(0, 9))
            w = {e: rng.randint(0, 22) * A for e in edges}
            q = {e: rng.randint(0, 50) * A for e in edges}
            ref = {}
            for flags in product([False, True], repeat=len(edges)):
                chosen = [e for e, yes in zip(edges, flags, strict=True) if yes]
                n = len(chosen)
                if (
                    len({i for i, _ in chosen}) != n
                    or len({j for _, j in chosen}) != n
                    or sum(w[e] for e in chosen) > LIMIT * n
                ):
                    continue
                ref[n] = min(ref.get(n, 10 * UNIT), sum(q[e] for e in chosen))
            self.assertEqual(exact(w, q, max(ref)), [ref[t] for t in range(len(ref))])

    def test_quota_exhaustive(self):
        rng = Random(25)
        for _ in range(100):
            data = {}
            for s in range(4):
                table = [(0, 0, 0)]
                for k in range(1, rng.randint(2, 5)):
                    low = rng.randint(0, 15 * k) * A
                    table.append(
                        (rng.randint(0, 10 * k) * A, low, low + rng.randint(0, 10) * A)
                    )
                data[s] = table
            for tag, j in [("G", 1), ("H", 2)]:
                opt = []
                for q in product(*(range(len(t)) for t in data.values())):
                    loss = sum(data[i][k][0] for i, k in enumerate(q))
                    proxy = sum(data[i][k][j] for i, k in enumerate(q))
                    if proxy <= sum(q) * LIMIT:
                        opt.append((-sum(q), loss, proxy, q))
                self.assertEqual(min(opt)[3], tuple(allocation(data, tag).values()))

    def test_proxy_gap(self):
        w = {(1, 3): 0.91, (2, 3): 0.80}
        q = {(1, 3): 0.75, (2, 3): 0.95}
        _, t, _ = choices(w, q)
        self.assertEqual(t[1], (9 * A, 5 * A, 25 * A))
        self.assertEqual(allocation({"x": t}, "G"), {"x": 1})
        self.assertEqual(allocation({"x": t}, "H"), {"x": 0})

    def test_conditional_gap(self):
        w = {(1, 3): 4 * A, (2, 3): 9 * A}
        q = {(1, 3): 25 * A, (2, 3): 6 * A}
        self.assertEqual(exact(w, q, 1), [0, 6 * A])

    def test_bridge(self):
        self.assertEqual(
            set(frozen({(1, 3): 0.99, (1, 2): 0.5, (2, 3): 0.5})), {(1, 2), (2, 3)}
        )

    def test_gate_and_zero(self):
        self.assertEqual(choices({(1, 3): 0.899}, {(1, 3): 1})[0], [()])
        self.assertEqual(
            choices({(1, 3): 0.9}, {(1, 3): 0.9})[1][-1], (LIMIT, LIMIT, LIMIT)
        )
        self.assertEqual(allocation({"x": [(0, 0, 0)]}, "G"), {"x": 0})

    def test_sum_probability_not_invariant(self):
        from math import exp

        def gap(c):
            def f(z):
                return 1 / (1 + exp(-z - c))

            return f(4) + f(0) - 2 * f(1.2)

        self.assertGreater(gap(-3), 0)
        self.assertLess(gap(0), 0)

    def test_coherence_redundancy(self):
        scores = {(a, a + 5): p for a, p in enumerate([0.95, 0.88, 0.87, 0.93])}
        _, t, _ = choices(scores, {e: p + 0.01 for e, p in scores.items()})
        for guard in ("G", "H"):
            self.assertEqual(allocation({"one": t}, guard)["one"], len(t) - 1)

    def test_arms(self):
        self.assertEqual(len(set(ARMS)), 18)
        self.assertEqual(set(MODELS), {spec(m)[0] for m in ARMS})


@unittest.skipUnless(
    find_spec("sklearn") and find_spec("cv2"), "Needs study environment"
)
class Leakage(unittest.TestCase):
    def test_three_levels(self):
        from select25_fit import BATCH, parts

        for h, train in zip(BATCH, parts(BATCH), strict=True):
            for j, sub in zip(train, parts(train), strict=True):
                for k, base in zip(sub, parts(sub), strict=True):
                    self.assertEqual(len(base), 1)
                    self.assertEqual({*base, h, j, k}, set(BATCH))

    def test_first_pass_labels(self):
        import pandas as pd

        from select25_fit import first_pass

        with self.assertRaises(ValueError):
            first_pass(pd.DataFrame(columns=["seq", "audit"]))

    def test_refuse_test_labels(self):
        import pandas as pd

        from select25_freeze import KEY, freeze

        with self.assertRaises(ValueError):
            freeze(pd.DataFrame(columns=[*KEY, *MODELS, "q", "direct"]), pd.DataFrame())

    def test_post_inputs(self):
        import pandas as pd

        from select25_fit import post_inputs

        x = pd.DataFrame(
            {
                "seq": ["a", "b"],
                "new": [1, 1],
                "boundary": [1, 0],
                "q": [0.8, 0.9],
                "z": [2.0, 2.0],
            }
        )
        self.assertEqual(post_inputs(x, "P").rival.sum(), 0)
        with self.assertRaises(ValueError):
            post_inputs(x.assign(strict_ok=True), "P")

    def test_offset(self):
        import numpy as np
        import pandas as pd

        from select25_fit import decompose

        seq = pd.Series(["a", "a", "b"])
        z = decompose(pd.Series([1.0, 2.0, 0.0]), pd.Series([3.0, 1.0, 6.0]), seq)
        self.assertTrue(np.allclose(z.S - z.base, z.RS - z.R))
        self.assertTrue(np.allclose((z.R - z.base).groupby(seq).mean(), 0))

    def test_zero_samples(self):
        import numpy as np

        from select25_fit import residual

        self.assertEqual(
            list(residual(np.zeros((0, 5)), np.array([]), np.array([]))), [0] * 5
        )


if __name__ == "__main__":
    unittest.main()
