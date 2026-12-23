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

    @unittest.skipUnless(
        ROOT and ANSWERS and Path(ANSWERS).is_file(), "private real export"
    )
    def test_secondary_replay(self):
        from holdout_audit import audit

        root = Path(ROOT)
        self.check("observed", audit(root, root / "node24-review.html", Path(ANSWERS)))

    def test_real_cost(self):
        t = read("observed/timing")
        a = read("observed/totals").set_index("arm")
        self.assertTrue(a.events.eq(8).all())
        self.assertAlmostEqual(t.active_s.sum(), 542.494)
        np.testing.assert_allclose(t.detail_s + t.other_s, t.active_s)
        np.testing.assert_allclose(t.groupby("arm").active_s.sum(), a.total_s)
        np.testing.assert_allclose(a.per_event_s * a.events, a.total_s)
        z = t.groupby("stage").sum(numeric_only=True)
        self.assertEqual(
            z.handled.to_dict(), dict(initial=32, qa=32, redo=3, pending=0)
        )
        self.assertAlmostEqual(z.at["redo", "active_s"], 16.239)
        self.assertEqual(z.labels.sum(), 170)
        self.assertEqual(z.views.sum(), 42)
        strata = read("observed/strata").groupby("arm")
        np.testing.assert_allclose(strata.active_s.sum(), a.total_s)
        v = read("observed/verification").set_index("arm")
        self.assertEqual(v.early.sum(), 7)
        self.assertEqual(v.early_redo.sum(), 0)
        self.assertTrue((v.deferred == v.qa_filled).all())
        self.assertTrue((v.deferred == v.final_filled).all())
        self.assertEqual(v.deferred.sum(), 12)
        self.assertEqual(v.older_same.sum(), 1)
        self.assertEqual(v.final_choice_change.sum(), 0)
        self.assertEqual(v.redo.sum(), z.at["redo", "handled"])

    def test_real_quality(self):
        q = read("observed/quality")
        self.assertTrue((q.available == q.direct + q.missed).all())
        self.assertTrue((q.accepted == q.direct + q.skip + q.unknown + q.wrong).all())
        self.assertTrue(
            (q.identity_known == q.identity_agree + q.identity_disagree).all()
        )
        z = q.query("stage=='final'").sum(numeric_only=True)
        self.assertEqual(z.identity_known, 69)
        self.assertEqual(z.accepted, 15)
        self.assertEqual(z.unknown, 1)
        self.assertEqual(z.still_open, 0)
        f = read("observed/support")
        self.assertTrue((f.binary + f.no_label == f.candidates).all())
        self.assertTrue(
            (
                f.compared
                == f.same_agree + f.different_agree + f.false_same + f.false_different
            ).all()
        )
        self.assertTrue(
            (f.binary == f.compared + f.same_unknown + f.different_unknown).all()
        )
        s = f.query("rule=='original'").set_index("subset")
        self.assertEqual(s.at["all", "compared"], z.identity_known)
        self.assertEqual(s.at["all", "binary"], z.labels)
        self.assertEqual(s.at["accepted", "same_unknown"], z.unknown)
        self.assertEqual(s.at["deferred", "same_agree"], 1)

    def test_conditional_tests(self):
        e = read("observed/effects").set_index("factor")
        t = read("observed/contrasts").set_index("factor")
        c = read("observed/components").set_index("stage")
        for k in t.index:
            r = t.loc[k]
            self.assertEqual(r.paths, 65536)
            self.assertEqual(r["tail"], e.at[k, "tail"])
            self.assertAlmostEqual(r["tail"] / r.paths, e.at[k, "p"])
            self.assertAlmostEqual((r.active_s - r.base_s) / 16, e.at[k, "delta_s"])
            self.assertAlmostEqual(
                r.active_s - r.base_s, r.detail_delta_s + r.remainder_delta_s
            )
            self.assertAlmostEqual(r.delta_s, c.drop("total")[k].sum())
            self.assertLess(r.lower95_s, 0)
            self.assertGreater(r.upper95_s, 0)
        self.assertAlmostEqual(e.at["stopping", "holm"], 2 * 4170 / 65536)
        self.assertAlmostEqual(e.at["ranking", "holm"], 46688 / 65536)
