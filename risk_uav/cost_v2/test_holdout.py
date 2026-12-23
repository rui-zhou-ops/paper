"""Public accounting tests plus opt-in private, real-data replay of node 24."""

import json
import os
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


ROOT = os.getenv("VISDRONE_NODE24_ROOT")
ANSWERS = os.getenv("VISDRONE_NODE24_ANSWERS")
PUBLIC = Path(__file__).parent / "results/holdout"


def read(name):
    return pd.read_csv(PUBLIC / (name + ".csv"))


class TestHoldout(unittest.TestCase):
    def check(self, folder, data):
        for key, v in data.items():
            with self.subTest(folder=folder, key=key):
                z = pd.read_csv(StringIO(v.to_csv(index=False)))
                pd.testing.assert_frame_equal(
                    z, read(folder + "/" + key), check_dtype=False, rtol=1e-7, atol=1e-8
                )

    def test_split(self):
        fit = json.loads((PUBLIC / "model.json").read_text())
        v, m = read("roster"), read("members")
        self.assertEqual(fit["batches"], [19, 20, 21, 22])
        self.assertEqual(fit["cameras"], m.seq.str[3:10].astype(int).tolist())
        old = pd.read_csv(PUBLIC.parent / "netcost/analysis/by_video.csv")
        self.assertTrue(set(fit["cameras"]).isdisjoint(old.seq.str[3:10].astype(int)))
        self.assertEqual(v.seq.nunique(), 5)
        self.assertEqual(v.frames.sum(), 1863)
        self.assertEqual(v.events.sum(), 649)
        self.assertEqual(
            v.set_index("seq").frames.to_dict(), m.set_index("seq").frames.to_dict()
        )

    def test_accounting(self):
        t = read("analysis/summary").set_index("method")
        v = read("analysis/by_video")
        self.assertEqual(len(v), 5 * len(t))
        self.assertTrue(t.events.eq(649).all())
        self.assertTrue((v.events == v.manual + v.auto).all())
        self.assertTrue((v.auto == v.correct + v.wrong + v.returns + v.unknown).all())
        self.assertTrue((v.correct == v.direct + v.skips).all())
        self.assertTrue(v.loc[v.auto.eq(0), "strict"].isna().all())
        self.assertTrue(
            (
                v.predicted_loss.dropna()
                <= v.loc[v.predicted_loss.notna(), "budget"] + 1e-7
            ).all()
        )
        for col in [
            "events",
            "auto",
            "direct",
            "skips",
            "unknown",
            "wrong",
            "returns",
            "manual",
            "fee_s",
            "net_proxy_s",
        ]:
            np.testing.assert_allclose(
                v.groupby("method")[col].sum().sort_index(),
                t[col].sort_index(),
                atol=1e-5,
            )
        np.testing.assert_allclose(t.strict, 1 - t.correct / t.auto)
        self.assertTrue(
            (
                t.passes == (t.strict.le(0.1) & t.manual.lt(t.at["fixed2", "manual"]))
            ).all()
        )
        self.assertFalse(t.passes.any())
        self.assertEqual(
            t.loc["net", ["auto", "unknown", "wrong", "direct"]].tolist(),
            [14, 3, 0, 11],
        )
        self.assertEqual(t.at["net", "manual"] - t.at["fixed2", "manual"], 58)

    def test_baselines(self):
        v = read("legacy/automatic").set_index("method")
        self.assertEqual(len(v), 41)
        self.assertTrue(v.loc[v.both, "diagnostic_only"].all())
        self.assertEqual(read("legacy/allocation").method.nunique(), 6)
        t = read("analysis/summary").set_index("method")
        for k in ["fixed2", "score", "fixed_volume"]:
            for field in ["auto", "correct", "wrong", "unknown", "returns", "manual"]:
                self.assertEqual(t.at[k, field], v.at[k, field])
        joint = (
            read("analysis/previous_decisions")
            .query("seq=='total' and method=='joint'")
            .iloc[0]
        )
        for field in ["auto", "correct", "direct", "unknown", "wrong"]:
            self.assertEqual(t.at["joint22", field], joint[field])

    def test_descriptive(self):
        q = read("diagnostics/opportunity").set_index("subset")
        self.assertTrue((q.loc["pool"] == q.loc["trial"] + q.loc["other"]).all())
        self.assertTrue((q.joint - q.score == q.gained - q.lost).all())
        self.assertEqual(
            q.loc["trial", ["events", "edges", "changed"]].tolist(), [32, 92, 12]
        )
        self.assertEqual(q.loc["pool", "events"], 331)
        f = read("diagnostics/followup")
        self.assertTrue((f.same + f.different + f.unresolved == f.strict_unknown).all())

    @unittest.skipUnless(ROOT, "private frozen allocation and estimators")
    def test_replay(self):
        from holdout_freeze import read_locked, seal
        from holdout_eval import inputs, trial
        from holdout_model import load_fitted, predict
        from holdout_trial import ARMS

        base = Path(ROOT)
        t, p = inputs(base)
        with TemporaryDirectory() as folder:
            out = Path(folder) / "pred"
            seal(predict(t, load_fitted(base / "fit")), out)
            read_locked(out, PUBLIC / "pred")
        v = trial(base)
        cases = v.drop_duplicates("group")
        self.assertEqual(cases.seq.nunique(), 5)
        self.assertEqual(cases.qa.nunique(), 32)
        self.assertEqual(v.groupby("arm").size().to_dict(), dict.fromkeys(ARMS, 23))
        self.assertEqual(
            cases.groupby("arm").changed.sum().to_dict(), dict.fromkeys(ARMS, 3)
        )
        self.assertTrue(cases.groupby("block").arm.nunique().eq(4).all())
        self.assertTrue(
            v.groupby(["block", "arm"]).size().unstack().nunique(axis=1).eq(1).all()
        )
        ids = list(zip(cases.seq, cases.target)) + list(zip(v.seq, v.other))
        self.assertEqual(len(set(ids)), len(ids))
        auto = p["choices"].query("method=='net'")
        self.assertTrue(
            set(zip(cases.seq, cases.target)).isdisjoint(zip(auto.seq, auto.new))
        )

    @unittest.skipUnless(ROOT, "private references")
    def test_references(self):
        from holdout_eval import evaluation, legacy
        from holdout_diagnose import diagnose

        for folder, func in [
            ("analysis", evaluation),
            ("legacy", legacy),
            ("diagnostics", diagnose),
        ]:
            self.check(folder, func(Path(ROOT)))

    @unittest.skipUnless(
        ROOT and ANSWERS and Path(ANSWERS).is_file(), "private real export"
    )
    def test_actual(self):
        from holdout_observed import summarize

        root = Path(ROOT)
        res = summarize(root, root / "node24-review.html", Path(ANSWERS))
        self.check("observed", res)
        q = res["quality"]
        self.assertTrue((q.direct + q.skip + q.unknown + q.wrong == q.accepted).all())
        self.assertTrue((q.available == q.direct + q.missed).all())
        e = res["effects"].set_index("factor")
        c = res["components"].set_index("stage")
        for k in ["ranking", "stopping", "combined"]:
            self.assertAlmostEqual(e.at[k, "delta_s"], c.at["total", k])
            self.assertAlmostEqual(c.at["total", k], c.drop("total")[k].sum())
