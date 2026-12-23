"""Checks for the held-out count, decision ledger and observed matched pilot."""

from pathlib import Path
import os
from unittest import TestCase, skipUnless
from itertools import combinations
import numpy as np
import pandas as pd
from proximal_source import PUBLIC, VIDEOS
from effort_source import VIDEOS as old21
from multiframe_source import VIDEOS as old20
from reliability_front import VIDEOS as old19
from unify_front import VIDEOS as old18
from separation import digest


def table(name):
    return pd.read_csv(PUBLIC / (name + ".csv"))


ROOT = os.getenv("VISDRONE_NODE22_ROOT")
REAL = os.getenv("VISDRONE_NODE22_ANSWERS")


class Proximal(TestCase):
    def test_roster(self):
        def ids(x):
            return {s.split("_")[0] for s in x}

        self.assertFalse(
            ids(VIDEOS) & (ids(old18) | ids(old19) | ids(old20) | ids(old21))
        )
        d = table("roster")
        self.assertEqual(dict(zip(d.seq, d.frames)), VIDEOS)
        self.assertEqual((d.frames.sum(), d.events.sum()), (1033, 376))
        import json

        self.assertEqual(
            digest(PUBLIC / "roster.csv"),
            json.loads((PUBLIC / "lock.json").read_text())["roster"],
        )
        a = table("legacy/automatic")
        self.assertEqual(len(a), 41)
        self.assertTrue((a.auto + a.manual == 376).all())
        self.assertTrue((a.auto == a.correct + a.wrong + a.unknown + a.returns).all())
        np.testing.assert_allclose(a.strict, 1 - a.correct / a.auto.replace(0, np.nan))
        self.assertEqual(table("legacy/allocation").method.nunique(), 6)
        self.assertEqual(set(a[a.both & ~a.diagnostic_only].method), {"fixed_volume"})

    def test_flow_and_risk(self):
        d = table("analysis/decisions")
        self.assertTrue((d.manual + d.auto == d.events).all())
        self.assertTrue((d.correct == d.direct + d.skip).all())
        self.assertTrue((d.auto == d.correct + d.unknown + d.wrong + d.returns).all())
        self.assertTrue(
            (
                (d.predicted.isna())
                | d.method.eq("joint_volume")
                | (d.predicted <= 0.100001)
            ).all()
        )
        self.assertTrue(
            (
                ~d.joint_pass
                | (d.strict.le(0.1) & d.vs_fixed.gt(0) & ~d.method.eq("joint_volume"))
            ).all()
        )
        for _, g in d.groupby(["node", "method"]):
            cols = [
                "correct",
                "auto",
                "manual",
                "direct",
                "events",
                "unknown",
                "wrong",
                "returns",
            ]
            np.testing.assert_array_equal(
                g[g.seq == "total"][cols].iloc[0], g[g.seq != "total"][cols].sum()
            )
        q = d.query("node==22 and seq=='total'").set_index("method")
        self.assertEqual(q.at["joint_volume", "auto"], q.at["fixed2", "auto"])
        self.assertFalse(q.joint_pass.any())
        a = table("analysis/gains")
        self.assertTrue((a.net == a.new_direct - a.lost_direct).all())
        f = table("analysis/funnel")
        self.assertTrue((f.direct_available == f.top_direct + f.lost_rank).all())
        self.assertTrue((f.top_direct == f.slot_direct + f.lost_slot).all())
        self.assertTrue((f.slot_direct == f.also_score + f.outside_score).all())
        self.assertTrue((f.selected_direct == f.also_score + f.other_direct).all())
        pd.testing.assert_frame_equal(
            f[f.node < 22].reset_index(drop=True), table("history")
        )

    def test_near_and_single(self):
        e = table("analysis/endpoint")
        self.assertTrue(e.brier.between(0, 1).all())
        self.assertTrue((e.matched + e.weak_only <= e.n).all())
        s = table("diagnosis/single")
        self.assertTrue((s.aligned + s.different + s.missing == s.events).all())
        self.assertTrue((s[s.layer == "any"].events == 48).all())
        self.assertEqual(
            table("legacy/enhancement")
            .query("seq=='total' and length=='one'")
            .remaining.iloc[0],
            151,
        )
        q = table("diagnosis/matched_rank")
        for _, z in q.groupby(["seq", "layer"]):
            k = z.set_index("model")
            self.assertTrue(
                (z.direct == k.at["eligible_score", "direct"] + z.gained - z.lost).all()
            )
            self.assertTrue((z.events == z.leads + z.held).all())
        from effort_feasibility import summarize

        self.assertEqual(
            summarize(22, "proximal/legacy")["pooled_net"],
            table("diagnosis/feasibility").pooled_net.iloc[0],
        )

    def test_timing_and_quality(self):
        t = table("observed/timing").set_index("arm")
        self.assertEqual(t.assigned.sum(), 48)
        self.assertTrue((t.viewed + t.exempt == t.assigned).all())
        self.assertTrue((t.exempt == 2 * t.closed).all())
        p = table("observed/paired").set_index("scope")
        self.assertAlmostEqual(
            p.at["group", "delta"],
            (t.at["adaptive", "active_s"] - t.at["ordinary", "active_s"]) / 8,
        )
        self.assertAlmostEqual(
            p.at["group", "delta"], p.at["remaining", "delta"] + p.at["first", "delta"]
        )
        np.testing.assert_allclose(p.exact_p, p["tail"] / p.paths)
        r = table("diagnosis/robust").iloc[0]
        self.assertEqual(r.extreme, p.at["group", "tail"])
        q = table("observed/quality")
        self.assertTrue((q.n == q.same + q.different + q.unknown).all())
        self.assertTrue(
            (
                q.n
                == q.accept
                + q.reject
                + q.exempt
                + q.yellow_other
                + q.yellow_uncertain
                + q.blue_other
                + q.blue_uncertain
            ).all()
        )
        u = table("diagnosis/human_target")
        self.assertTrue(
            (u.n == u.first_vehicle + u.first_other + u.first_unknown).all()
        )

    def check_tables(self, name, data):
        for key, t in data.items():
            with self.subTest(file=key):
                expected = table(name + "/" + key)
                self.assertEqual(list(t.columns), list(expected.columns))
                for col in expected:
                    if pd.api.types.is_numeric_dtype(expected[col]):
                        np.testing.assert_allclose(
                            pd.to_numeric(t[col]).to_numpy(float),
                            expected[col].to_numpy(float),
                            atol=1e-8,
                            rtol=1e-8,
                            equal_nan=True,
                        )
                    else:
                        self.assertEqual(
                            t[col].fillna("").astype(str).tolist(),
                            expected[col].fillna("").astype(str).tolist(),
                        )

    @skipUnless(ROOT, "Needs original videos and historical decisions")
    def test_private_decisions(self):
        from proximal_model import run
        from proximal_freeze import read_locked, evaluate
        from proximal_eval import summarize
        from tempfile import TemporaryDirectory

        base = Path(ROOT)
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)
            run(base, dest)
            for i in range(19, 23):
                read_locked(dest / f"node{i}", PUBLIC / "pred" / f"node{i}")
        self.check_tables("analysis", summarize(base))
        self.check_tables("legacy", evaluate(base))

    @skipUnless(ROOT and REAL, "Needs actual reply and original images")
    def test_private_trial(self):
        import proximal_observed, proximal_diagnosis
        from proximal_trial import read_trial

        root = Path(ROOT)
        v = read_trial(root)
        self.assertEqual(len(set(zip(v.seq, v.target)) | set(zip(v.seq, v.other))), 64)
        self.assertEqual(v.groupby("pair").seq.nunique().max(), 1)
        self.assertTrue((v.groupby(["pair", "arm"]).size() == 3).all())
        self.check_tables(
            "observed",
            proximal_observed.summarize(root, root / "node22-review.html", Path(REAL)),
        )
        self.check_tables("diagnosis", proximal_diagnosis.summarize(root, Path(REAL)))
