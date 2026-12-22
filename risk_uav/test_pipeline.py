import unittest

from experiment import FOLD, GRID, METHODS, ROOT, np, pd, select
from policy import Events, continuation, decide, evaluate, pack
from policy import features as policy_features
from prepare import replay, stable_id


def features(frame):
    return policy_features(frame.assign(seq="v"))


def segment(first, count, x=100.0):
    return np.array(
        [[t, x, 80.0, 30.0, 12.0, 0.9] for t in range(first, first + count)]
    )


class Pipeline(unittest.TestCase):
    def test_first_observation_is_eligible_and_future_free(self):
        a = {1: segment(1, 5), 2: segment(8, 1)}
        b = {1: segment(1, 5), 2: segment(8, 11)}
        one, _ = replay(a, {}, 21)
        many, _ = replay(b, {(i, k): 1 for i in range(1, 20) for k in (1, 2)}, 21)
        self.assertEqual(len(one), 4)
        self.assertEqual(one.iloc[0].reverse, -1)
        self.assertEqual(many.iloc[0].audit, "correct")
        self.assertEqual(one.iloc[0].audit, "unknown")
        np.testing.assert_equal(features(one.iloc[:1]), features(many.iloc[:1]))

    def test_future_return_not_anticipated(self):
        a = {1: np.vstack([segment(1, 5), segment(11, 1)]), 2: segment(8, 9)}
        b = {1: segment(1, 5), 2: segment(8, 9)}
        x, _ = replay(a, {}, 20)
        y, _ = replay(b, {}, 20)
        self.assertEqual(x.delay.tolist(), [0, 2])
        np.testing.assert_equal(features(x), features(y.iloc[:2]))
        self.assertEqual(x.audit.unique().tolist(), ["returns"])

    def test_invariant_to_future_coordinates(self):
        old = segment(1, 5)
        new = segment(8, 11)
        changed = new.copy()
        changed[3:, 1:3] += 1000.0
        a, _ = replay({1: old, 2: new}, {}, 20)
        b, _ = replay({1: old, 2: changed}, {}, 20)
        np.testing.assert_equal(features(a.iloc[:2]), features(b.iloc[:2]))
        self.assertNotEqual(a.residual.iloc[2], b.residual.iloc[2])

    def test_conflicting_and_insufficient_gt(self):
        a = segment(1, 5)
        self.assertIsNone(stable_id({(t, 1): 3 for t in (1, 2)}, a, 1))
        owners = {(t, 1): 3 for t in (1, 2, 3)}
        self.assertEqual(stable_id(owners, a, 1), 3)
        owners[4, 1] = 8
        self.assertIsNone(stable_id(owners, a, 1))

    def test_real_frames_end_and_missing_observations(self):
        x, _ = replay(
            {1: segment(1, 5), 2: np.vstack([segment(8, 1), segment(13, 1)])}, {}, 14
        )
        self.assertEqual(x.delay.tolist(), [0, 2, 5])
        self.assertEqual(x.n.tolist(), [1, 1, 2])
        ev, truth = pack(x.assign(seq="v"), [0.5, 0.6, 0.9], {"v": 14})
        result = evaluate(ev, truth, decide(ev, "fixed10", 0.8))
        self.assertEqual((result["auto"], result["wait_sum"]), (0, 6))

    def test_one_to_one_chronological_commitment(self):
        k = pd.DataFrame({"seq": ["a", "a", "b"], "start": [7, 8, 8], "new": [5, 6, 7]})
        p = np.array(
            [[0.9, 0.91, 0.94, 0.99], [0.95, 0.99, 0.98, 0.99], [0.9, 0.9, 0.9, 0.9]]
        )
        ev = Events(k, p, np.ones_like(p, int), np.array([20] * 3))
        a = decide(ev, "now", 0.8)
        np.testing.assert_equal(a[1], [True, False, True])
        np.testing.assert_equal(a[3], [False, True, False])

    def test_all_three_actions_and_later_scores(self):
        k = pd.DataFrame({"seq": ["a", "b", "c"], "start": [1, 2, 3], "new": [4, 5, 6]})
        p = np.array(
            [[0.9, 0.1, 0.3, 0.5], [0.2, 0.95, 0.3, 0.4], [0.1, 0.99, 0.99, 0.99]]
        )
        ev = Events(k, p, np.ones_like(p, int), np.array([11] * 3))
        values = continuation(np.tile([0.21, 0.98, 0.99, 0.99], (50, 1)), 0.8, 0.003)
        a = decide(ev, "adaptive", 0.8, values)
        np.testing.assert_equal(a[1], [True, True, False])
        np.testing.assert_equal(a[2], [0, 2, 0])

    def test_calibration_fallback(self):
        self.assertGreater(
            select([{"auto": 29, "correct": 29, "q": 0.95, "wait_sum": 0}], 0.1), 1
        )
        self.assertGreater(
            select([{"auto": 40, "correct": 32, "q": 0.75, "wait_sum": 0}], 0.1), 1
        )
        self.assertEqual(
            select([{"auto": 40, "correct": 36, "q": 0.8, "wait_sum": 1}], 0.1), 0.8
        )


class Integration(unittest.TestCase):
    def test_archived_results(self):
        for case in ["SORT30", "ByteTrack30", "SORT90", "ByteTrack90"]:
            data = pd.read_csv(ROOT / "data" / f"{case}_audit.csv")
            self.assertEqual(len(data), 20)
            self.assertEqual(data.frames.sum(), 16592)
            results = pd.read_csv(ROOT / "results" / f"{case}_result_folds.csv")
            self.assertTrue(
                (
                    results.auto
                    == results.correct
                    + results.wrong
                    + results.unknown
                    + results.returns
                ).all()
            )
            self.assertTrue((results.events == results.auto + results.review).all())
            self.assertTrue((results.fold != results.cal_fold).all())
            self.assertTrue(((results.cal_auto >= 30) | (results.q > 1)).all())
            self.assertEqual(len(results), len(METHODS) * 3 * 5)
            self.assertTrue(
                (
                    results.groupby(["target", "method"]).events.sum()
                    == data.events.sum()
                ).all()
            )
            links = pd.read_csv(ROOT / "results" / f"{case}_decisions.csv.gz")
            self.assertTrue((links.seq.str[:3].map(FOLD) == links.fold).all())
            self.assertFalse(links.duplicated(["seq", "new", "method"]).any())
            a = links[links.decision == "accept"]
            self.assertFalse(a.duplicated(["seq", "old", "method"]).any())
            self.assertTrue((a.score >= a.q - 1e-7).all())
            for method, r in links.groupby("method"):
                self.assertEqual(len(r), data.events.sum())
                self.assertTrue((r.wait.between(0, 10)).all())
            grid = pd.read_csv(ROOT / "results" / f"{case}_curve.csv")
            self.assertEqual(len(grid), len(METHODS) * len(GRID))


if __name__ == "__main__":
    unittest.main()
