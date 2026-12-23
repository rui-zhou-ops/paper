"""Form semantics only. No test decisions are treated as participant records."""

import unittest
from strata_timing import classify, validate_corrections, version_tag, tag
from strata_time_analysis import OUT, PAIR, pd


class ChoiceTests(unittest.TestCase):
    def setUp(self):
        self.design = pd.DataFrame(
            [["test", 1, 3, 2, 4, "C", 1, 1], ["test", 3, 7, 5, 7, "L", 0, 2]],
            columns=PAIR + ["winner", "role", "swap", "item"],
        )
        self.form = dict(tag=version_tag(True), rows=[dict(item=1, answer="both")])
        self.ref = pd.DataFrame(
            [["test", 1, 3, 2, "correct"], ["test", 5, 4, 2, "correct"]],
            columns=PAIR + ["audit"],
        )

    def test_dual_identity(self):
        z = validate_corrections(self.form, self.design)
        self.assertEqual(len(z), 1)
        for swap in [0, 1]:
            d = classify(z.assign(swap=swap), self.ref, v2=True)
            self.assertTrue(d.clear.all() and not d.wrong.any())
        with self.assertRaises(ValueError):
            classify(z, self.ref)
        legacy = classify(z.assign(answer="A"), self.ref)
        self.assertTrue(legacy.unknown.all())
        self.assertTrue(classify(z.assign(answer="A"), self.ref, v2=True).wrong.all())
        self.ref.loc[1, "audit"] = "unknown"
        self.assertTrue(classify(z, self.ref, v2=True).unknown.all())
        self.ref.loc[1, "audit"] = "wrong"
        self.assertTrue(classify(z, self.ref, v2=True).wrong.all())
        self.assertFalse(classify(z.assign(answer="B"), self.ref, v2=True).wrong.any())

    def test_version_separation(self):
        for other in [tag(), version_tag()]:
            with self.assertRaises(ValueError):
                validate_corrections(dict(self.form, tag=other), self.design)
        for rows in [
            [],
            [dict(item=2, answer="both")],
            [dict(item=3, answer="A")],
            self.form["rows"] * 2,
            [dict(item=1, answer="both", active=0)],
        ]:
            with self.assertRaises(ValueError):
                validate_corrections(dict(self.form, rows=rows), self.design)

    def test_real_summary(self):
        t = pd.read_csv(OUT / "posthoc_conflict_choices.csv")
        self.assertTrue((t.n == t.both + t.only_one + t.neither + t.unclear).all())
        p = pd.read_csv(OUT / "paired.csv")
        non = p[p.role.isin(["L", "H"])]
        kept = pd.read_csv(OUT / "posthoc_without_conflicts.csv").iloc[0]
        for key in ("pairs", "full_s", "staged_s", "staged_faster"):
            self.assertAlmostEqual(kept[key], non[key].sum())
