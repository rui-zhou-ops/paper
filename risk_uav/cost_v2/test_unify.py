"""Regression checks for the external holdout and the old real-answer replay."""

import os
import json
from pathlib import Path
from unittest import TestCase, skipUnless
import numpy as np
import pandas as pd

from unify_freeze import PUBLIC, frozen, digest
from unify_front import VIDEOS
from unify_trial import read_trial, assign, design
from unify_review import payload
from unify_eval import evaluate
from unify_identity import replay17
import unify_diagnosis
import unify_feedback
import unify_observed


class Unify(TestCase):
    def test_observed(self):
        def read(name):
            return pd.read_csv(PUBLIC / "observed" / (name + ".csv"))

        t = read("timing").set_index("ui")
        d = read("paired").iloc[0]
        self.assertEqual(t.loc["single", "pages"], 2 * d.pairs)
        self.assertEqual(t.loc["shared", "pages"], d.pairs)
        self.assertAlmostEqual(
            t.loc["shared", "active_s"] - t.loc["single", "active_s"], d.delta_s
        )
        self.assertEqual(t.relations.sum(), 32)
        g = read("quality")
        self.assertTrue((g.same + g.different + g.unknown + g.returns == g.n).all())
        self.assertTrue((g.agree <= g.same + g.different).all())
        self.assertEqual(g[g.role == "all"].n.sum(), 32)
        self.assertEqual(
            g[g.role == "overlap"].accepted.sum(), read("identity").approved.sum()
        )
        f = read("scene")
        self.assertTrue((f.original - f.after == f.lost_ids - f.gained_ids).all())
        self.assertTrue((f.groupby("method").removed.diff().dropna() <= 0).all())
        self.assertEqual(f.original.nunique(), 1)

    @skipUnless(
        os.getenv("VISDRONE_NODE18_ROOT") and os.getenv("VISDRONE_NODE18_ANSWERS"),
        "Private export",
    )
    def test_answers(self):
        base = Path(os.environ["VISDRONE_NODE18_ROOT"])
        for m in (unify_observed, unify_feedback):
            result = m.summarize(
                base,
                base / "node18-review.html",
                Path(os.environ["VISDRONE_NODE18_ANSWERS"]),
                base / "val.zip",
            )
            self.check_tables({"observed/" + k: v for k, v in result.items()})

    def test_coverage(self):
        self.assertEqual(
            json.loads((PUBLIC / "lock.json").read_text())["roster"],
            digest(PUBLIC / "roster.csv"),
        )
        w = pd.read_csv(PUBLIC / "workload.csv")
        self.assertEqual(set(w.seq), set(VIDEOS))
        self.assertTrue((w.links + w.duplicates == w.relations).all())
        self.assertTrue((w.groups * 2 + w.singletons == w.relations).all())
        self.assertTrue((w.groups + w.singletons == w.shared_pages).all())
        self.assertTrue((w.manual + w.auto == w.events).all())
        a = pd.read_csv(PUBLIC / "automatic.csv").set_index("method")
        self.assertTrue(a.events.eq(w.events.sum()).all())
        self.assertTrue((a.auto == a.correct + a.unknown + a.wrong + a.returns).all())
        np.testing.assert_allclose(a.strict, 1 - a.correct / a.auto.replace(0, np.nan))
        self.assertFalse(a[a.auto.eq(0)].both.any())
        self.assertTrue(
            a.loc[["no_road", "unify"], "mean_bound_input"]
            .dropna()
            .le(0.10000001)
            .all()
        )
        self.assertEqual(w.auto.sum(), a.loc["unify", "auto"])

    def test_fusion(self):
        for name in ["geometry", "prior_geometry"]:
            q = pd.read_csv(PUBLIC / (name + ".csv"))
            if name == "prior_geometry":
                q["group"] = "prior"
            for _, g in q.groupby("group"):
                baseline = g[g.method.eq("separate")].iloc[0]
                self.assertEqual(len(g), 4)
                self.assertTrue((g.excess + g.matched == g.boxes).all())
                self.assertTrue((g.matched + g.loss - g.gain == baseline.matched).all())
                self.assertTrue(
                    (
                        g.loc[~g.method.eq("separate"), "boxes"]
                        == baseline.observations
                    ).all()
                )
        v = pd.read_csv(PUBLIC / "overlap.csv")
        self.assertTrue((v.same + v.different + v.unknown == v.pairs).all())
        s = pd.read_csv(PUBLIC / "posthoc_scenes.csv")
        self.assertTrue((s.original - s.after == s.lost_ids - s.gained_ids).all())
        self.assertTrue(
            (s.after - s.original == s.added_matches - s.lost_matches).all()
        )
        r = pd.read_csv(PUBLIC / "posthoc_risk.csv")
        self.assertTrue((r.within_10 <= r.within_20).all())

    def check_tables(self, tables):
        for name, d in tables.items():
            with self.subTest(name=name):
                pd.testing.assert_frame_equal(
                    d.reset_index(drop=True),
                    pd.read_csv(PUBLIC / (name + ".csv")),
                    check_dtype=False,
                    rtol=1e-8,
                    atol=1e-8,
                )

    @skipUnless(
        os.getenv("UAVDT_NODE17_ROOT") and os.getenv("UAVDT_NODE14_ZIP"),
        "Historical private files",
    )
    def test_replay17(self):
        self.check_tables(
            replay17(
                Path(os.environ["UAVDT_NODE17_ROOT"]),
                Path(os.environ["UAVDT_NODE14_ZIP"]),
            )
        )

    @skipUnless(os.getenv("VISDRONE_NODE18_ROOT"), "New private files")
    def test_external(self):
        root = Path(os.environ["VISDRONE_NODE18_ROOT"])
        self.check_tables(evaluate(root, root / "val.zip"))
        self.check_tables(unify_diagnosis.run(root, root / "val.zip"))

    @skipUnless(os.getenv("VISDRONE_NODE18_ROOT"), "New private files")
    def test_locked(self):
        root = Path(os.environ["VISDRONE_NODE18_ROOT"])
        t = frozen(root)
        assign0 = read_trial(root)
        jobs, totals = assign(root, t)
        pd.testing.assert_frame_equal(totals, assign0["counts"])
        pd.testing.assert_frame_equal(jobs, assign0["jobs"], check_dtype=False)
        d = design(jobs)
        pd.testing.assert_frame_equal(d, assign0["trial"], check_dtype=False)
        used = set()
        pages = payload(root)["tasks"]
        for key, g in d.groupby("pair"):
            self.assertEqual(g.seq.nunique(), 1)
            self.assertEqual(g.kind.nunique(), 1)
            self.assertEqual(len(g), 4)
            self.assertEqual(g.item.nunique(), 3)
            for ui, z in g.groupby("ui"):
                self.assertEqual(len(z), 2)
                self.assertEqual(z.item.nunique(), 1 if ui == "shared" else 2)
                self.assertEqual(len({str(pages[i - 1]["target"]) for i in z.item}), 1)
                ids = {(z.seq.iloc[0], k) for k in [*z.target, *z.other]}
                self.assertEqual(len(ids), 3)
                self.assertFalse(used & ids)
                used.update(ids)
        for s, v in t["overlap"].groupby("seq"):
            hold = v[v.suspect]
            auto = t["automatic"].query("seq==@s and method=='unify'")
            self.assertFalse(
                (set(auto.old) | set(auto.new)) & (set(hold.a) | set(hold.b))
            )
            batch = v[v.batch]
            self.assertEqual(len(set(batch.a) | set(batch.b)), 2 * len(batch))
