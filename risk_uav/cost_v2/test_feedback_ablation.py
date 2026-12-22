"""Regression and budget checks using only the public candidate table."""

import unittest

import pandas as pd

from feedback_ablation import BUDGET, HERE, PAIR, compare, controls


class FeedbackCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = pd.read_csv(HERE / "results/SORT30_top.csv.gz")
        cls.features = cls.top.drop(columns="audit")

    def test_public_controls(self):
        expected = pd.read_csv(HERE / "results/feedback_ablation.csv").set_index("rule")
        actual = compare(self.top).set_index("rule")
        self.assertEqual(set(actual.index), {"ignore_feedback", "score_only"})
        pd.testing.assert_frame_equal(
            actual, expected.loc[actual.index], check_dtype=False
        )
        self.assertTrue((actual.pairs + actual.manual == 3356).all())

    def test_independent_ranking_and_matching(self):
        ranked = (
            self.features.query("delay == 2 and score >= 0.25")
            .sort_values(
                ["score", "seq", "start", "new"], ascending=[False, True, True, True]
            )
            .drop_duplicates(["seq", "old"])
            .query("score >= 0.4 and identity >= 0.95")
        )
        quotas = ranked.tail(BUDGET).seq.value_counts()
        c = controls(self.features, quotas)
        pd.testing.assert_frame_equal(
            c["score_only"].reset_index(drop=True),
            ranked.head(BUDGET)[PAIR].reset_index(drop=True),
        )
        want = pd.concat([ranked[ranked.seq == k].head(n) for k, n in quotas.items()])
        self.assertEqual(
            set(map(tuple, c["score_within_video"].values)),
            set(map(tuple, want[PAIR].values)),
        )
        with self.assertRaisesRegex(ValueError, "per-video"):
            controls(self.features, pd.Series({"absent": BUDGET}))


if __name__ == "__main__":
    unittest.main()
