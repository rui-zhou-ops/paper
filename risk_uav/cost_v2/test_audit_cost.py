"""Independent checks on the frozen design and prospective sensitivity analysis."""

import unittest
from fractions import Fraction

from scipy.stats import hypergeom

from audit_cost import (
    CONTROLS,
    DESIGNS,
    FUTURE,
    PRIMARY,
    N,
    assess,
    evaluate,
    joint_paths,
    mass,
    optimize,
    routes,
    verify_rules,
)


class OperatingCharacteristics(unittest.TestCase):
    def test_frozen_and_control_boundaries(self):
        verify_rules()
        self.assertEqual(DESIGNS[PRIMARY], (36, 73))

    def test_conditional_count_is_exact(self):
        for method, (a, b) in DESIGNS.items():
            for k in range(N + 1):
                paths, go = routes(k, method)
                self.assertEqual(paths, joint_paths(k, a, b))
                self.assertTrue(0 <= go <= 1)
                self.assertLessEqual(paths[b, 1] + paths[b, 2], go)

    def test_infeasible_conditionals_and_extremes(self):
        self.assertEqual(mass(621, 656, 37, 0), 0)
        self.assertEqual(mass(621, -1, 37, 1), 0)
        self.assertEqual(evaluate(0)["expected_saved"], 124)
        self.assertEqual(evaluate(N)["expected_saved"], -497)
        self.assertEqual(evaluate(N)["expected_fallback"], 621)
        self.assertEqual(routes(1, PRIMARY)[1], Fraction(36, 657))
        for k in (-1, N + 1):
            with self.assertRaises(ValueError):
                evaluate(k)

    def test_against_hypergeometric_cdf(self):
        for k in [1, 12, 60, 62, 63, 64, 72, 221, 610, 656]:
            for name, (n, c) in CONTROLS.items():
                self.assertAlmostEqual(
                    evaluate(k, name)["p_pass"], hypergeom.cdf(c, N, k, n)
                )
            h = hypergeom(N, k, 36)
            expected = h.pmf(0)
            for x in (1, 2):
                if 0 <= k - x <= 621:
                    expected += h.pmf(x) * hypergeom.cdf(2 - x, 621, k - x, 37)
            self.assertAlmostEqual(evaluate(k)["p_pass"], expected)

    def test_workload_and_false_pass(self):
        rows, table = assess()
        self.assertEqual(len(rows), 5 * (N + 1))
        for r in rows:
            self.assertAlmostEqual(
                r["expected_auto"] + r["expected_audit"] + r["expected_fallback"], N
            )
            self.assertAlmostEqual(r["expected_saved"] + r["expected_manual"], 2859)
            self.assertLessEqual(r["p_unsafe_pass"], 0.05)
            self.assertLessEqual(r["p_unsafe_pass"], r["p_pass"])
        for k in range(N + 1):
            self.assertGreaterEqual(
                evaluate(k, FUTURE)["expected_saved"], evaluate(k)["expected_saved"]
            )
            self.assertLessEqual(
                evaluate(k, FUTURE)["expected_audit"], evaluate(k)["expected_audit"]
            )
        current = table[0]
        self.assertEqual(current["last_K_saving"], 14)
        self.assertEqual(current["K_at_max"], 63)
        self.assertAlmostEqual(current["max_unsafe_pass"], 0.03691208361)

    def test_minimum_second_look_under_joint_limit(self):
        grid = optimize()
        self.assertEqual(len(grid), 37)
        self.assertEqual(min(r["total"] for r in grid if r["within_5pct"]), 66)
        self.assertAlmostEqual(grid[-1]["max_unsafe_pass"], 0.03691208361)
        self.assertGreater(
            next(r for r in grid if r["total"] == 65)["max_unsafe_pass"], 0.05
        )
