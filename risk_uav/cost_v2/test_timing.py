"""Only synthetic timings are used for verification."""

import unittest

import pandas as pd

from timing_study import DURATIONS, HERE, analyze, schedule


class TimingTests(unittest.TestCase):
    def test_assignment(self):
        t = schedule()
        pd.testing.assert_frame_equal(
            t, pd.read_csv(HERE / "results/timing_template.csv")
        )
        self.assertTrue(t.groupby(["method", "reviewer"]).events.sum().eq(1678).all())
        self.assertTrue(t.groupby(["method", "reviewer"]).size().eq(10).all())
        self.assertTrue(t.groupby(["seq", "reviewer"]).size().eq(1).all())
        self.assertTrue(t.groupby(["seq", "method"]).size().eq(1).all())

    def test_validation_and_paired_cost(self):
        t = schedule()
        with self.assertRaises(ValueError):
            analyze(t)
        t["completed"] = 1
        t["manual_events"] = t.events
        t[DURATIONS] = 0.0
        t["routine_s"] = t.events * 2.0
        t.loc[t.method == "chain", "correction_s"] = 7
        p = analyze(t.sample(frac=1, random_state=6030))
        self.assertTrue(p.seconds_saved.eq(-7).all())
        self.assertEqual(p.group.nunique(), 9)
        for col, value in [
            ("anchor_s", -1),
            ("anchor_s", float("nan")),
            ("manual_events", 5000),
            ("seq", "M9999"),
        ]:
            with self.subTest(col=col), self.assertRaises(ValueError):
                tmp = t.copy()
                tmp.loc[0, col] = value
                analyze(tmp)
