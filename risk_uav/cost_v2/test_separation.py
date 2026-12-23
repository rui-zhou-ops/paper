"""Checks on public summaries, training isolation and optional original data."""

from itertools import combinations
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from separation import (
    RES,
    FOLD,
    VIDEOS,
    PAIR,
    estimates,
    paired,
    take_separate,
    screen,
    np,
    pd,
    freeze,
    digest,
)
from separation_eval import evaluate, locked
from separation_tail import diagnosis
from new_tracks import Tracker

PUBLIC = RES / "separation"


def read(prefix, table):
    return pd.read_csv(PUBLIC / f"{prefix}_{table}.csv")


class SeparationStudy(unittest.TestCase):
    def test_holdout_and_receipt(self):
        r = read("held", "roster")
        self.assertEqual(dict(zip(r.seq, r.frames)), VIDEOS)
        self.assertEqual((r.frames.sum(), r.events.sum()), (5043, 739))
        self.assertFalse(set(r.seq.str[:3]) & set(FOLD))
        lock = json.loads((PUBLIC / "held_lock.json").read_text())
        self.assertEqual(lock["files"]["roster"], digest(PUBLIC / "held_roster.csv"))
        self.assertGreater(lock["fixed_cut"], 1)

    def test_tracker_and_event_selection(self):
        t = Tracker()
        box = np.array([[10.0, 12.0, 20.0, 30.0]])
        self.assertFalse(t.step(box))
        self.assertFalse(t.step(box))
        self.assertEqual(t.step(box)[0][0], 1)
        self.assertFalse(t.step(np.empty((0, 4))))
        self.assertEqual(t.step(box)[0][0], 1)
        for _ in range(2):
            t.step(np.empty((0, 4)))
        self.assertFalse(t.step(box))
        d = pd.DataFrame(
            [
                ["V", 20, 5, 1, 0.7],
                ["V", 20, 5, 2, 0.8],
                ["V", 22, 6, 2, 0.9],
                ["V", 25, 7, 3, 0.1],
            ],
            columns=PAIR + ["score"],
        )
        self.assertEqual(screen(d).new.tolist(), [6])

    def test_match_only_identical_pair(self):
        d = pd.DataFrame(
            [["V", 5, 3, 1, 2], ["V", 5, 3, 2, 2], ["V", 5, 3, 1, 10]],
            columns=PAIR + ["delay"],
        )
        _, x = paired(d, np.array([[1], [2], [3]]))
        np.testing.assert_array_equal(x, [[1, 3, 0], [2, 0, 1]])

    def test_no_held_labels(self):
        d = pd.read_csv(RES.parent / "data/SORT30_context.csv.gz")
        raw = pd.read_csv(RES.parent.parent / "data/SORT30.csv.gz")
        idx = raw[raw.delay.isin([2, 10])].groupby(raw.seq.str[:3]).head(80).index
        raw = raw.loc[idx].copy()
        x = d.loc[idx, ["pre_confidence", "post_support"]].to_numpy()
        test = raw.seq.str[:3].map(FOLD).eq(0)
        target = raw.drop(columns="audit")
        orig = estimates(raw, x, target, x, False)
        raw.loc[test, "audit"] = "returns"
        mod = estimates(raw, x, target, x, False)
        hold = orig.seq.str[:3].map(FOLD).eq(0)
        pd.testing.assert_frame_equal(orig[hold], mod[hold])
        np.testing.assert_allclose(orig.issue + orig.evidence, orig.risk)
        np.testing.assert_allclose(orig.issue, orig.return_p + orig.error)
        with self.assertRaisesRegex(ValueError, "Leaking"):
            estimates(raw, x, target, x, True)

    def test_joint_optimum_matches_enumeration(self):
        rng = np.random.default_rng(6030)
        for _ in range(12):
            p = rng.dirichlet([1, 2, 2], size=8)
            d = pd.DataFrame({"issue": p[:, 0], "evidence": p[:, 1]})
            d.index += 31
            i, j = take_separate(d, "joint", 2)
            self.assertFalse(set(i) & set(j))
            exact = max(
                10 * p[list(a), 0].sum() + p[list(b), 1].sum()
                for a in combinations(range(8), 2)
                for b in combinations(set(range(8)) - set(a), 2)
            )
            self.assertAlmostEqual(
                10 * d.loc[i].issue.sum() + d.loc[j].evidence.sum(), exact
            )

    def test_budget_and_reference_accounting(self):
        for prefix, n in [("held", 739), ("development", 3356)]:
            a = read(prefix, "automatic")
            self.assertTrue((a.manual + a.auto == n).all())
            self.assertTrue(
                (a.auto == a.correct + a.wrong + a.unknown + a.returns).all()
            )
            self.assertTrue(a.loc[a.auto == 0, "strict"].isna().all())
            v = read(prefix, "auto_by_video")
            v = v[v.method.eq("split")]
            self.assertTrue((v.estimated.dropna() <= 0.1 + 1e-9).all())
            for post in ("", "posthoc_"):
                pv = read(prefix, post + "priority_by_video")
                self.assertTrue((pv.candidates // 10 == pv.slots).all())
                self.assertTrue(
                    (pv.weighted == 10 * pv.identity_hits + pv.evidence_hits).all()
                )
                self.assertTrue((pv.identity_hits <= pv.any_issue).all())
                self.assertTrue((pv.evidence_hits <= pv.any_unknown).all())
                self.assertTrue((pv.issues == pv.wrong + pv.returns).all())
                wanted = pv.groupby(["pool", "method"]).sum(numeric_only=True)
                reported = (
                    read(prefix, post + "priority")
                    .set_index(["pool", "method"])
                    .sort_index()
                )
                for c in ("weighted", "slots", "identity_hits", "evidence_hits"):
                    pd.testing.assert_series_equal(wanted[c], reported[c])
            s = read(prefix, "posthoc_stages").set_index("stage")
            for c in ("n", "correct", "wrong", "unknown", "returns"):
                self.assertEqual(
                    s.loc["screened", c] + s.loc["manual_below025", c],
                    s.loc["deconflicted", c],
                )
        dev = read("development", "automatic").set_index("method")
        self.assertEqual(
            [*dev.loc[["fixed2", "score", "node12"], "auto"]], [497, 657, 266]
        )

    @unittest.skipUnless(
        os.getenv("UAVDT_NODE13_TRACKS") and os.getenv("UAVDT_NODE13_ZIP"),
        "Needs the private front end and the original toolkit",
    )
    def test_sealed_pipeline(self):
        tracks = Path(os.environ["UAVDT_NODE13_TRACKS"])
        archive = Path(os.environ["UAVDT_NODE13_ZIP"])
        for name, folder in (("development", None), ("held", tracks)):
            with TemporaryDirectory() as tmp:
                base = Path(tmp)
                freeze(base / "sealed", folder)
                receipt = json.loads((base / "sealed" / "lock.json").read_text())
                self.assertEqual(
                    receipt, json.loads((PUBLIC / f"{name}_lock.json").read_text())
                )
                evaluate(base / "sealed", base / "result", folder, archive)
                fields = list((base / "result").glob("*.csv"))
                self.assertEqual(len(fields), 6)
                for f in fields:
                    self.assertEqual(f.read_bytes(), (PUBLIC / f.name).read_bytes())
                cohort, tail = diagnosis(base / "sealed", folder, archive)
                self.assertEqual(cohort, name)
                for key, frame in tail.items():
                    csv = frame.to_csv(index=False, lineterminator="\n", float_format="%.10g")
                    self.assertEqual(
                        csv.encode(), (PUBLIC / f"{name}_posthoc_{key}.csv").read_bytes()
                    )
                with (base / "sealed" / "queues.csv").open("a") as f:
                    f.write("changed")
                with self.assertRaisesRegex(ValueError, "Changed decision"):
                    locked(base / "sealed")


if __name__ == "__main__":
    unittest.main()
