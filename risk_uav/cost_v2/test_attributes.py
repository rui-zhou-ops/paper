"""Public accounting, visual logic and optional replay of the sealed run."""

import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import attributes_context
import attributes_diagnosis
import attributes_eval
import attributes_review
from attributes_freeze import PUBLIC, MAIN, EXTRA, VOLUME, locked
from attributes_model import summarize, compare, pd, np
from attributes_vision import TRAIN, VIDEOS, vote
from separation import digest


def result(key):
    return pd.read_csv(PUBLIC / (key + ".csv"))


class AttributeTests(TestCase):
    def test_groups(self):
        self.assertEqual(len(TRAIN), 15)
        self.assertFalse({s[:3] for s in TRAIN} & {s[:3] for s in VIDEOS})
        receipt = json.loads((PUBLIC / "lock.json").read_text())
        self.assertEqual(len(receipt), 11)
        self.assertEqual(digest(PUBLIC / "roster.csv"), receipt["roster"])
        self.assertEqual(result("roster").frames.sum(), 2155)
        v = result("validity")
        self.assertEqual(v.n.sum(), 810)
        self.assertTrue((v.sampled == 4).all())
        self.assertEqual(v.sampled.sum(), 24)
        with self.assertRaises(ValueError):
            attributes_review.validate(
                dict(tag=attributes_review.tag(), rows=[]), pd.DataFrame()
            )

    def test_support(self):
        pred = np.array([[15, 15, 25, 25, 0.99, 5], [0, 0, 10, 10, 0.71, 7]])
        box = np.array([0, 0, 10, 10])
        np.testing.assert_array_equal(vote(box, pred), [0, 0, 0.71])
        np.testing.assert_array_equal(vote(box, pred[:1]), [0, 0, 0])
        rows = np.zeros((3, 47))
        rows[:, 0] = [1, 2, 3]
        rows[:, 4:6] = 20
        rows[:, 6] = [0.25, 0.5, 0]
        camera = np.zeros((4, 3))
        camera[:, 2] = 1
        a = summarize(rows, camera)
        self.assertFalse(a.weak)
        rows[1, 6] = 0.49
        self.assertTrue(summarize(rows, camera).weak)
        camera[:, 2] = 0
        self.assertFalse(summarize(rows, camera).weak)
        rows[0, 6] = 0.24
        self.assertTrue(summarize(rows, camera).weak)

    def test_conflict(self):
        rows = np.zeros((3, 47))
        rows[:, 0] = [1, 2, 3]
        rows[:, 4:6] = 20
        rows[:, 6] = 0.8
        camera = np.zeros((4, 3))
        camera[:, 2] = 1
        rows[:, 2] = [0, 5, 10]
        a = summarize(rows, camera)
        rows[:, 9] = 30
        self.assertFalse(compare(a, summarize(rows, camera))["conflict"])
        rows[:, 6:8] = [0, 0.8]
        self.assertTrue(compare(a, summarize(rows, camera))["conflict"])
        rows[:, 9] = 0
        rows[:, 2] = [10, 5, 0]
        self.assertTrue(compare(a, summarize(rows, camera))["conflict"])
        camera[:, 2] = 0
        self.assertFalse(compare(a, summarize(rows, camera))["conflict"])

    def test_accounting(self):
        v = result("automatic").set_index("method")
        self.assertTrue((v.auto + v.manual == 741).all())
        self.assertTrue((v.auto == v.correct + v.unknown + v.returns + v.wrong).all())
        self.assertTrue(v.strict.isna().equals(v.auto.eq(0)))
        np.testing.assert_allclose(v.strict, 1 - v.correct / v.auto)
        self.assertEqual(v.loc[MAIN, "auto"], 1)
        self.assertEqual(v.loc[MAIN, "saved_vs_fixed2"], -34)
        self.assertFalse(v.both.any())
        by = result("auto_by_video")
        for k in ("auto", "manual", "correct", "unknown", "wrong", "returns"):
            pd.testing.assert_series_equal(
                by.groupby("method")[k].sum(), v[k].sort_index()
            )
        used = by[by.method.isin(set(EXTRA) - set(VOLUME)) & by.auto.gt(0)]
        self.assertTrue(used.mean_bound_input.le(0.10000001).all())

    def test_screen(self):
        s = result("screen").set_index("gate")
        self.assertTrue((s.held + s.retained == 2263).all())
        self.assertTrue(
            (
                s.held_same + s.held_wrong + s.held_returns + s.held_unknown == s.held
            ).all()
        )
        self.assertEqual(s.loc["conflict", "held_same"], 0)
        self.assertEqual(s.loc["conflict", "held_wrong"], 46)
        self.assertEqual(s.loc[MAIN, "lost_events"], 79)
        self.assertEqual(
            s.loc[MAIN, "held"],
            s.loc["weak", "held"]
            + s.loc["conflict", "held"]
            - s.loc["overlap", "held"],
        )
        c = result("posthoc_context")
        self.assertEqual(c.edges.sum(), 2263)
        self.assertEqual(c[c.weak].edges.sum(), s.loc["weak", "held"])
        w = result("posthoc_workload")
        self.assertTrue((w["empty"] + w.with_candidates == 735).all())
        self.assertTrue((w.extra_pairs + w.with_candidates == w.pairs).all())
        q = result("posthoc_comparison").set_index("method")
        self.assertTrue((q.extra_pairs + q.manual - q.empty_events == q.pairs).all())
        self.assertEqual(q.loc["conflict_only", "delta_extra_pairs"], -290)
        self.assertEqual(q.loc["conflict_only", "delta_empty_events"], 37)
        self.assertEqual(q.loc["conflict_only", "lost_events"], 0)


@skipUnless(
    os.getenv("UAVDT_NODE16_ROOT") and os.getenv("UAVDT_NODE14_ZIP"),
    "Local node 16 files required",
)
class LocalAttributeTests(TestCase):
    def test_replay(self):
        root = Path(os.environ["UAVDT_NODE16_ROOT"])
        archive = Path(os.environ["UAVDT_NODE14_ZIP"])
        flags = root.parent / "node15/observed/visual.csv"
        flags = flags if flags.exists() else None
        t = locked(root / "locked")
        self.assertEqual(t["pilot"][["seq", "track"]].drop_duplicates().shape[0], 24)
        outcomes = attributes_eval.run(root.parent, root / "locked", archive, flags)
        outcomes.update(attributes_diagnosis.run(root, archive))
        outcomes.update(attributes_context.run(root, archive, flags))
        for name, d in outcomes.items():
            with self.subTest(name=name):
                pd.testing.assert_frame_equal(
                    d.reset_index(drop=True),
                    result(name),
                    check_dtype=False,
                    rtol=1e-8,
                    atol=1e-8,
                )
