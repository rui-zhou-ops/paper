"""Checks on constructed numbers and tiny graphs. No study cases or human responses."""

import unittest
from fractions import Fraction as F
from itertools import combinations, product
from random import Random

from capacity import LIMIT, profile
from evid25_core import ARMS, HEADS, envelope, interval, project, soft_weights
from nest25_core import cap, pack
from select25_joint import exact


def squared(x, y, w):
    return sum(h * (a - b) ** 2 for h, a, b in zip(w, x, y, strict=True))


class Math(unittest.TestCase):
    def test_vertices_and_suffix(self):
        vertices = [(1,) * i + (0,) * (3 - i) for i in range(4)]
        for z in product([F(0), F(1, 3), F(3, 4), F(1)], repeat=3):
            for w in product((1, 4), repeat=3):
                p = project(z, w)
                self.assertTrue(p[0] >= p[1] >= p[2])
                self.assertEqual(
                    p[-1],
                    min(
                        sum(w[j] * z[j] for j in range(i, 3)) / sum(w[i:])
                        for i in range(3)
                    ),
                )
                for y in vertices:
                    self.assertGreaterEqual(
                        squared(z, y, w), squared(p, y, w) + squared(z, p, w)
                    )

    def test_segment(self):
        for z in product([F(0), F(1, 2), F(1)], repeat=3):
            for w in product((F(1, 3), F(4)), repeat=3):
                path = [F(i, 8) for i in range(9)]
                ys = [project(z, tuple(1 + t * (u - 1) for u in w))[-1] for t in path]
                self.assertIn(ys, [sorted(ys), sorted(ys, reverse=True)])
                for line in (F(1, 4), F(1, 2), F(9, 10)):
                    hit = interval(z, w, line)
                    self.assertTrue(hit is None or hit[0] == 0 or hit[1] == 1)
                    for t, y in zip(path, ys, strict=True):
                        self.assertEqual(
                            y >= line, hit is not None and hit[0] <= t <= hit[1]
                        )

    def test_direct_can_worsen(self):
        z = (0.2, 0.4, 0.9)
        p = project(z, (3, 1, 1))
        self.assertGreater((p[-1] - 1) ** 2, (z[-1] - 1) ** 2)
        self.assertLess(p[-1], 0.6)
        self.assertEqual(project((0.6, 0.6, 0.6), (1, 1, 1))[-1], 0.6)

    def test_weights(self):
        self.assertAlmostEqual(soft_weights((0, 0, 0), 0, (0, 0.5, 1))[1], 1 / 0.51)
        for w in [(1, 0, 1), (1, -2, 3), (1, float("nan"), 1)]:
            with self.assertRaises(ValueError):
                project((0, 0.1, 1), w)

    def test_bridge(self):
        g = {
            (1, 2): (0.1, 0.52, 0.55),
            (2, 3): (0.7, 0.62, 0.58),
            (1, 3): (0.97, 0.96, 0.95),
        }

        def result(w):
            return cap(
                profile(pack({e: project(z, w)[-1] for e, z in g.items()})["frozen"])
            )

        self.assertEqual((result((1, 1, 1)), result((1, 1, 20))), (1, 0))

    def test_graph_bounds(self):
        rng = Random(2514)
        for _ in range(100):
            g = {
                e: tuple(
                    rng.choice((0.12, 0.31, 0.68, 0.87, 0.95, 0.99)) for _ in range(3)
                )
                for e in combinations(range(4), 2)
            }
            lower, upper, lo, hi = envelope(g)
            w = {e: tuple(rng.uniform(0.1, 10) for _ in range(3)) for e in g}
            z = pack({e: project(t, w[e])[2] for e, t in g.items()})["frozen"]
            self.assertTrue(lower.keys() <= z.keys() <= upper.keys())
            self.assertTrue(cap(lo) <= cap(profile(z)) <= cap(hi))

    def test_conditional_against_enumeration(self):
        rng = Random(2531)
        for _ in range(120):
            g = {e: rng.randrange(0, 4) * LIMIT for e in combinations(range(4), 2)}
            f = {e: rng.randrange(2) for e in g}
            k = cap(profile(g))
            ref = []
            for i in range(k + 1):
                ref.append(
                    min(
                        sum(f[e] for e in m)
                        for m in combinations(g, i)
                        if len({e[0] for e in m}) == i
                        and len({e[1] for e in m}) == i
                        and sum(g[e] for e in m) <= i * LIMIT
                    )
                )
            self.assertEqual(exact(g, f, k), ref)


class Study(unittest.TestCase):
    def test_credit(self):
        from evid25_credit import relaxed

        rng = Random(25)
        for _ in range(120):
            w = [rng.randrange(4) * LIMIT for _ in range(7)]
            y = [rng.randrange(2) for _ in w]
            best = max(
                sum(y[i] for i in subset)
                for n in range(8)
                for subset in combinations(range(7), n)
                if sum(w[i] for i in subset) <= n * LIMIT
            )
            self.assertEqual(best, relaxed(w, y)["ceiling"])

    def test_oracle_dp(self):
        from evid25_oracle import convolution

        f = [[0, 0, 1], [0, 1, 1, 1], [0, 0]]
        self.assertEqual(
            convolution(f),
            [
                min(
                    sum(t[i] for t, i in zip(f, p, strict=True))
                    for p in product(range(3), range(4), range(2))
                    if sum(p) == k
                )
                for k in range(7)
            ],
        )

    def test_rank_limit(self):
        import pandas as pd

        from evid25_fit import apply_rank, logits

        p = pd.Series([0.1, 0.5, 0.8, 0.7])
        result = apply_rank(
            p, pd.Series([100.0, -8.0, 6.0, 2.0]), pd.Series([1, 1, 1, 2])
        )
        delta = logits(result) - logits(p)
        self.assertEqual(p[0], result[0])
        self.assertAlmostEqual(delta[1], -1)
        self.assertAlmostEqual(delta[2], 1)
        self.assertAlmostEqual(delta[3], 0)
        self.assertNotAlmostEqual(result.mean(), p.mean())

    def test_pair_imbalance(self):
        import pandas as pd

        from evid25_fit import pairwise

        x = pd.DataFrame({"x": [1.0, 0.0, 0.0, 1.0, 1.0, 1.0]})
        seq = pd.Series([1, 1, 2, 2, 2, 2])
        direct = pd.Series([True, False, True, False, False, False])
        beta, n, k = pairwise(x, x.x * 0, seq, direct)
        self.assertEqual((n, k), (2, 4))
        self.assertAlmostEqual(beta[0], 0)

    def test_banned_fields(self):
        import pandas as pd

        from evid25_freeze import KEY, validate

        s = pd.DataFrame(
            columns=KEY + [a + "_" + h for a in ARMS for h in HEADS] + ["audit"]
        )
        with self.assertRaisesRegex(ValueError, "Unapproved"):
            validate(s, None)

    def test_relative_features(self):
        import pandas as pd

        from evid25_fit import REL, evidence

        e = pd.DataFrame(
            dict(
                seq=[1, 1, 1],
                track=[1, 2, 3],
                head=[0, 0, 1],
                **{k: [0.1, 0.8, 0.8] for k in REL},
            )
        )
        v = pd.DataFrame(
            {
                "seq": [1, 1, 1],
                "old": [1, 2, 1],
                "new": [3, 3, 3],
                "score": [1, 2, 3],
                "motion_error": 0,
                "T_worst": 0,
            }
        )
        z = evidence(v, e)
        self.assertEqual(z.shape, (3, 36))
        self.assertEqual(z.o_pct_size.tolist(), [0.5, 1.0, 0.5])
        self.assertEqual(z.new_rel_score.sum(), 0)
        self.assertTrue(z.equals(evidence(v.assign(audit=0), e.assign(reason="ok"))))


if __name__ == "__main__":
    unittest.main()
