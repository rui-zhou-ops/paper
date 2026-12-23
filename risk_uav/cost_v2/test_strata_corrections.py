"""Aggregate accounting and optional byte-for-byte replay from the two local exports."""

import os
from pathlib import Path
import unittest
from types import SimpleNamespace
from strata_corrections import OUT, PUBLIC, run, time_relation, reference_by_display, pd

INPUTS = ("LOCKED", "TRACKS", "ZIP", "ANSWERS", "CORRECTIONS")


def read(name):
    return pd.read_csv(OUT / (name + ".csv"))


class CorrectionReplay(unittest.TestCase):
    def test_swap_and_intervals(self):
        for swap, a in [(0, "unknown"), (1, "correct")]:
            ref = reference_by_display(
                SimpleNamespace(swap=swap, audit="unknown", rival="correct")
            )
            self.assertEqual(ref["A"], a)
            self.assertNotEqual(ref["A"], ref["B"])
        self.assertEqual(time_relation([7, 8], [4, 5]), ("separate", 1))
        self.assertEqual(time_relation([1, 2], [3]), ("separate", 0))
        self.assertEqual(time_relation([1, 3], [2]), ("overlapping_ranges", None))
        self.assertEqual(time_relation([2, 3], [3, 4]), ("shared_frame", None))
        with self.assertRaises(ValueError):
            time_relation([], [1])

    def test_counts(self):
        t = read("transitions").iloc[0]
        self.assertEqual(t.supplemented, t.changed + t.unchanged)
        self.assertEqual(t.changed, t.single_to_both + t.other_changes)
        self.assertLessEqual(t.supplemented, t.eligible)
        q = read("questions").set_index("version")
        self.assertTrue((q.n == q.only_one + q.both + q.neither + q.unresolved).all())
        self.assertTrue((q.clear == q.agreement + q.errors).all())
        self.assertTrue((q.n == t.supplemented).all())
        ref = read("relations").set_index("version")
        self.assertTrue(
            (ref.positive == ref.supported + ref.contradicted + ref.unclear).all()
        )
        self.assertTrue(
            (
                ref.loc["original"] + ref.loc["added"] - ref.loc["removed"]
                == ref.loc["supplement"]
            ).all()
        )
        for v in q.index:
            self.assertEqual(
                ref.loc[v, "positive"], q.loc[v, "only_one"] + 2 * q.loc[v, "both"]
            )
        r = read("intervals").iloc[0]
        self.assertEqual(r.dual, q.loc["supplement", "both"])
        self.assertEqual(r.dual, r.separate + r.shared_frame + r.overlapping_ranges)
        self.assertLessEqual(r.within_30, r.separate)

    def test_time_anchored_to_v1(self):
        d = read("v1_sensitivity").set_index("scenario")
        pair = pd.read_csv(PUBLIC / "timing/paired.csv").set_index("role").loc["all"]
        book = (
            pd.read_csv(PUBLIC / "timing/projections.csv")
            .query("scenario=='mixed' and method=='strata'")
            .iloc[0]
        )
        self.assertEqual(d.loc["all_v1", "pairs"], pair.pairs)
        self.assertAlmostEqual(
            d.loc["all_v1", "saved_fraction"], pair.saved_fraction, places=6
        )
        self.assertAlmostEqual(
            d.loc["all_v1", "projected_reduction"], book.saved_vs_low_fraction, places=6
        )
        self.assertEqual(
            d.loc["omit_changed_pairs", "pairs"],
            pair.pairs - read("transitions").iloc[0].changed_pairs,
        )
        prior = pd.read_csv(PUBLIC / "timing/posthoc_without_conflicts.csv").iloc[0]
        self.assertAlmostEqual(
            d.loc["omit_all_conflict_pairs", "saved_fraction"],
            prior.saved_fraction,
            places=6,
        )
        self.assertTrue(
            pd.isna(d.loc["omit_all_conflict_pairs", "projected_reduction"])
        )

    @unittest.skipUnless(
        all(os.getenv("UAVDT_NODE14_" + k) for k in INPUTS),
        "Local node 14 records required",
    )
    def test_replay(self):
        inputs = [Path(os.environ["UAVDT_NODE14_" + k]) for k in INPUTS]
        snapshots = [p.read_bytes() for p in inputs[-2:]]
        outputs = run(*inputs)
        self.assertEqual(set(outputs), {p.stem for p in OUT.glob("*.csv")})
        for key, t in outputs.items():
            self.assertEqual(
                t.to_csv(
                    index=False, lineterminator="\n", float_format="%.10g"
                ).encode(),
                (OUT / (key + ".csv")).read_bytes(),
            )
        self.assertEqual(snapshots, [p.read_bytes() for p in inputs[-2:]])


if __name__ == "__main__":
    unittest.main()
