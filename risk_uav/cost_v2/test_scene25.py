"""25K. Finite mathematical checks and input isolation. No human responses."""

import unittest
from importlib.util import find_spec
from itertools import product
from random import Random

from capacity import LIMIT, UNIT
from scene25_allocate import optima
from scene25_pareto import solve


class Allocation(unittest.TestCase):
    def test_exhaustive(self):
        # Independent enumeration. Includes equal marginal costs and zero quotas.
        alternatives = [[0], [0, 4], [0, 6, 18], [0, 1, 19], [0, 5, 10]]
        for curves in product(alternatives, repeat=3):
            data = {
                i: [x * (UNIT // 100) for x in curve] for i, curve in enumerate(curves)
            }
            for delta in [0, UNIT // 50, UNIT // 20]:
                ref = {}
                for q in product(*(range(len(c)) for c in curves)):
                    n = sum(q)
                    cost = sum(data[i][k] for i, k in enumerate(q))
                    z = (cost + delta * max(q), max(q), cost)
                    ref[n] = min(ref.get(n, z), z)
                self.assertEqual(
                    {k: z[:3] for k, z in optima(data, delta).items()}, ref
                )

    def test_not_a_prefix(self):
        c = [0, 6 * (UNIT // 100)]
        z = optima({"a": c, "b": c}, UNIT // 20)
        self.assertGreater(z[1][0], LIMIT)
        self.assertLess(z[2][0], 2 * LIMIT)

    def test_same_volume_diversification(self):
        a = UNIT // 100
        curves = {1: [0, 7 * a, 14 * a], 2: [0, 8 * a]}
        self.assertEqual(optima(curves, 0)[2][:3], (14 * a, 2, 14 * a))
        self.assertEqual(optima(curves, 5 * a)[2][:3], (20 * a, 1, 15 * a))

    def test_nonconvex(self):
        with self.assertRaises(ValueError):
            optima({1: [0, LIMIT, LIMIT]}, 0)

    def test_too_expensive(self):
        with self.assertRaises(ValueError):
            optima({1: [0, LIMIT + 1]}, 0)

    def test_zero(self):
        self.assertEqual(optima({1: [0]}, 0), {0: (0, 0, 0, ())})

    def test_pareto_enumeration(self):
        rng = Random(25)
        for _ in range(40):
            cap = {0: 3, 1: 4, 2: 4}
            profiles = {}
            for s in cap:
                profiles[s] = {
                    (k, f): rng.randint(0, k)
                    for k in range(6)
                    for f in range(min(k + 1, 2))
                }
            ref = set()
            for choices in product(*[p.items() for p in profiles.values()]):
                if (
                    sum(k for (k, _), _ in choices) != 11
                    or sum(f for (_, f), _ in choices) > 1
                ):
                    continue
                d = sum(e for _, e in choices)
                shift = sum(max(0, cap[i] - k) for i, ((k, _), _) in enumerate(choices))
                ref.add((shift, d))
            ref = {
                x
                for x in ref
                if not any(y != x and y[0] <= x[0] and y[1] <= x[1] for y in ref)
            }
            ans = solve(cap, profiles, 11, 11)
            self.assertEqual(ref, {(r["dropped"], r["edits"]) for r in ans})


@unittest.skipUnless(
    find_spec("sklearn") and find_spec("cv2"), "Needs local ML environment"
)
class Inputs(unittest.TestCase):
    def test_partition(self):
        from scene25_evidence import reason

        a = [None, None, None]
        self.assertEqual(reason([2, 2, 2], [1] * 3), "ok")
        self.assertEqual(reason([2, 2, 2, 1], [1] * 4), "mixed")
        self.assertEqual(reason([2, 2, None], [0.5] * 3), "assignment")
        self.assertEqual(reason(a, [0.3] * 3), "below50")
        self.assertEqual(reason(a, [0.1, 0, 0]), "sparse")
        self.assertEqual(reason(a, [0] * 3), "disjoint")

    def test_middle(self):
        import numpy as np

        from scene25_evidence import intermediate

        by = {
            1: {0: np.array([0, 0, 2, 2])},
            2: {4: np.array([4, 0, 2, 2])},
            3: {i: np.array([i, 0, 2, 2]) for i in (1, 2, 3)},
        }
        self.assertEqual(intermediate(1, 2, by, [(3, 1, 3, 3)]), [1, 1, 1, 0.0, 0.0])
        self.assertEqual(intermediate(1, 2, by, [(3, 1, 4, 4)]), [0, 0, 0, 5.0, 5.0])

    def test_weights(self):
        import pandas as pd

        from scene25_fit import SCENE, event_weights, weights

        x = pd.DataFrame(
            {
                "seq": ["a", "a", "b"],
                "new": [1, 1, 2],
                "old": [5, 6, 6],
                **{k: [0.0, 0.0, 1.0] for k in SCENE},
            }
        )
        y = x.iloc[:1].assign(seq="c")
        self.assertEqual(list(event_weights(x)), [0.75, 0.75, 1.5])
        self.assertEqual(list(weights(x, y, "equal")), [0.75, 0.75, 1.5])
        w = weights(x, y, "local")
        self.assertAlmostEqual(w.sum(), 3)
        self.assertGreater(w[0] + w[1], w[2])
        self.assertGreater(w[2], 0)

    def test_reject_held_labels_and_overlap(self):
        import pandas as pd

        from scene25_fit import CONTEXT, EXTRA, SCENE, calibrate

        a = pd.DataFrame(
            [dict.fromkeys([*SCENE, *CONTEXT, *EXTRA, "joint", "joint_m"], 0.5)]
        ).assign(seq="a")
        for x in (a, a.assign(seq="b", audit="unknown")):
            with self.assertRaisesRegex(
                (ValueError, AssertionError, RuntimeError), "Calibration leak"
            ):
                calibrate(a, pd.DataFrame(index=a.index), x, "ESAM")

    def test_whitelist(self):
        from scene25_fit import ARMS, CONTEXT, END, EXTRA, MID, SCENE, features

        self.assertEqual(len(set(ARMS)), 17)
        fields = SCENE + CONTEXT + EXTRA + END + MID + features([], "RT")
        self.assertFalse(
            set(fields)
            & {
                "audit",
                "reason",
                "strict_ok",
                "direct",
                "skipped",
                "node",
                "seq",
                "old_status",
                "new_status",
            }
        )


if __name__ == "__main__":
    unittest.main()
