"""Node 12. Check assignment, finite-population control and archived evidence."""

from itertools import product
from math import comb
import os
import unittest

from allocation import (
    HERE,
    POLICIES,
    analyze,
    assign,
    fit_risks,
    matrices,
    np,
    optimize,
    pd,
    population,
    FOLD,
)
from allocation_audit import assess, design, limits


def public(name):
    return pd.read_csv(HERE / "results" / f"allocation_{name}.csv")


class Planning(unittest.TestCase):
    def test_integer_solutions_match_exhaustive_search(self):
        rng = np.random.default_rng(52)
        choices = np.asarray(list(product([0, 1], repeat=8)))
        for cost in (0, 5, 10, 20):
            for _ in range(10):
                r = rng.uniform(0.01, 0.27, 8)
                w = r * rng.random(8)
                value = 1 - cost * w
                feasible = choices[(choices @ (r - 0.1)) <= 1e-12]
                decision = optimize(r, w, cost, 0.1)
                self.assertLessEqual((r - 0.1) @ decision, 1e-9)
                self.assertAlmostEqual(decision @ value, max(feasible @ value), 8)
        self.assertFalse(optimize([0.15], [0.1], 10, 0.1).any())
        with self.assertRaises(ValueError):
            optimize([0.05], [0.3], 10, 0.1)

    def test_exact_limits_all_populations(self):
        # Independent enumeration checks every K for the limit and its successor.
        for N in (2, 19, 20, 31, 48, 73):
            sizes, cutoffs = limits(N)
            for n, a in zip(sizes.tolist(), cutoffs.tolist()):
                unsafe = (N - n) // 10 + 1
                for c in (a, a + 1):
                    worst = max(
                        sum(
                            comb(k, x) * comb(N - k, n - x)
                            for x in range(min(k - unsafe, c, n) + 1)
                        )
                        for k in range(N + 1)
                    )
                    self.assertEqual(20 * worst <= comb(N, n), c == a)
        self.assertEqual(design(1, 0), (1, -1))
        self.assertEqual(assess(0, 0, 0, 3356)["reference_expected_manual"], 3356)

    def test_design_does_not_use_observed_count(self):
        for r in public("checks").itertuples():
            alt = assess(r.pool, r.predicted_ceiling, 0, 3356)
            self.assertEqual((r.inspect, r.max_fail), (alt["inspect"], alt["max_fail"]))
            self.assertLessEqual(r.worst_unsafe, 0.05)
            self.assertAlmostEqual(
                r.reference_expected_manual,
                3356 - (r.pool - r.inspect) * r.pass_at_reference,
                5,
            )
            if r.max_fail == 0:
                p = comb(r.pool - r.reference_failures, r.inspect) / comb(
                    r.pool, r.inspect
                )
                self.assertAlmostEqual(p, r.pass_at_reference, 10)

    def test_reject_labels(self):
        labels = pd.DataFrame({"audit": ["wrong"]})
        with self.assertRaises(ValueError):
            population(labels, labels)
        with self.assertRaises(ValueError):
            assign(labels)

    def test_held_labels_cannot_change_scores(self):
        keys, x = matrices()
        # Small balanced-by-group slice to exercise training and test isolation.
        idx = keys.groupby(keys.seq.str[:3]).head(70).index
        k = keys.loc[idx].reset_index(drop=True)
        sample = {"late": x["late"][idx]}
        hold = k.seq.str[:3].map(FOLD).eq(3)
        a = fit_risks(k, sample)
        k.loc[hold, "audit"] = "unknown"
        b = fit_risks(k, sample)
        pd.testing.assert_frame_equal(a[hold], b[hold])

    def test_tables(self):
        t = public("summary").set_index("strategy")
        v = public("videos")
        self.assertTrue((v.manual + v.auto == v.events).all())
        self.assertTrue((v.correct + v.wrong + v.unknown + v.returns == v.auto).all())
        self.assertTrue(v.loc[v.auto == 0, "strict"].isna().all())
        self.assertTrue((t.events == 3356).all())
        self.assertTrue((v.groupby("strategy").seq.nunique() == 20).all())
        for name, (_, cap, _) in POLICIES.items():
            self.assertTrue(
                (v.loc[v.strategy.eq(name), "predicted"].dropna() <= cap + 1e-9).all()
            )
        for name, values in [
            ("fixed2", [497, 416, 4, 77]),
            ("score657", [657, 562, 1, 94]),
        ]:
            self.assertEqual(
                t.loc[name, ["auto", "correct", "wrong", "unknown"]].tolist(), values
            )
        counts = v.pivot(index="seq", columns="strategy", values="auto")
        for method in ("score_matched", "risk_matched"):
            self.assertTrue(counts[method].equals(counts.primary))
        h = public("human")
        self.assertTrue(
            (h.flagged_issues + h.approved_issues == h.wrong + h.returns).all()
        )
        self.assertTrue(
            (
                h.flagged_correct + h.flagged_issues + h.flagged_unknown
                == h.different + h.uncertain
            ).all()
        )
        self.assertFalse(
            {"id", "seq", "answer", "old", "new", "view_ms", "edits"} & set(h)
        )
        curve = public("budget_posthoc")
        self.assertTrue((curve.manual + curve.remaining == 3356).all())
        self.assertTrue(
            (curve.strict_fails - curve.remaining // 10 == curve.gap_to_target).all()
        )

    @unittest.skipUnless(
        os.environ.get("UAVDT_NODE12_REVIEW"), "Private export not supplied"
    )
    def test_private_replay(self):
        tables = analyze(os.environ["UAVDT_NODE12_REVIEW"])
        self.assertEqual(len(tables), 10)
        for name, df in tables.items():
            pd.testing.assert_frame_equal(
                df.reset_index(drop=True),
                public(name),
                check_dtype=False,
                atol=1e-8,
                rtol=1e-7,
            )


if __name__ == "__main__":
    unittest.main()
