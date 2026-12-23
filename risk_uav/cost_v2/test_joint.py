"""Prospective node 17 accounting and optional local replay."""

import os
from pathlib import Path
from unittest import TestCase, skipUnless
from joint_eval import run, MODES
import joint_diagnosis
import joint_observed
import joint_postreview
from joint_freeze import PUBLIC, ARMS, PAIR, EVENT, require, np, pd
from joint_trial import read_trial, inputs, design
from joint_model import posterior
from joint_map import cues
from joint_review import payload
from separation import digest
import json


class JointTests(TestCase):
    def test_review_balance_and_accounting(self):
        def read(name):
            return pd.read_csv(PUBLIC / "observed" / (name + ".csv"))

        idx = ["cohort", "ui"]
        d = read("timing").merge(read("quality"), on=idx, validate="one_to_one")
        d = d.merge(
            read("display"), on=idx + ["pages", "relations"], validate="one_to_one"
        )
        self.assertEqual(len(d), 6)
        self.assertTrue((d.candidates == d.relations).all())
        self.assertTrue(
            (d.same + d.different + d.unknown + d.returns == d.relations).all()
        )
        self.assertTrue(
            (
                d.explicit_right + d.explicit_wrong + d.known_no_binary
                == d.same + d.different
            ).all()
        )
        self.assertTrue(
            (
                d.confirmed_accept + d.wrong_accept + d.unconfirmed_accept == d.accepted
            ).all()
        )
        self.assertTrue((d.missed_same + d.confirmed_accept == d.same).all())
        self.assertTrue((d.wall_s >= d.active_s).all())
        self.assertTrue((d.eligible == d.explicitly_reviewed).all())
        self.assertTrue((d.reviewed_same + d.reviewed_different == d.eligible).all())
        self.assertEqual(d.hidden.sum(), 0)
        for row in read("paired").itertuples():
            g = d[d.cohort.eq(row.cohort)].set_index("ui")
            self.assertTrue(g.pages.eq(row.pairs).all())
            self.assertEqual(g.relations.nunique(), 1)
            self.assertAlmostEqual(
                g.loc["fold", "active_s"] - g.loc["full", "active_s"], row.delta_s
            )
            self.assertAlmostEqual(row.mean_delta_s * row.pairs, row.delta_s)
        z = d[d.cohort.eq("pooled")]
        self.assertEqual(z.pages.sum(), 10)
        self.assertEqual(z.relations.sum(), 26)
        self.assertEqual(z.explicit_right.sum(), 14)
        self.assertEqual(z.unknown.sum(), 12)
        self.assertEqual(z.unknown.sum(), read("support").under_three.sum())
        w = read("windows")
        self.assertTrue((w.frames == w.matched + w.competition + w.no_eligible).all())
        s = read("structure").iloc[0]
        self.assertEqual(
            s.pages_positive, s.complete + s.overlap + s.missing + s.contradiction
        )
        self.assertEqual(s.confirmed_same, z.confirmed_accept.sum())
        self.assertLessEqual(s.iou_ge_half, s.pair_frames)

    def test_cues(self):
        self.assertFalse(any(cues(None, None)))
        p = np.array([173.0, 254.0])
        self.assertEqual(cues(142, (p, p + 1, 40.0, True))[-1], 1)
        self.assertEqual(cues(142, (p, p + 1, 40.0, False))[-1], 0)
        v = np.array([0, 0.1, 0.5, 0.9, 1])
        np.testing.assert_allclose(posterior(v, 1), v)
        self.assertTrue((posterior(v, 0.25) <= v).all())
        self.assertTrue((posterior(v, 4) >= v).all())

    def test_population_and_risk(self):
        for arm, n in zip(ARMS, [60, 104]):
            root = PUBLIC / arm
            receipt = json.loads((root / "lock.json").read_text())
            self.assertEqual(digest(root / "roster.csv"), receipt["roster"])
            a = pd.read_csv(root / "automatic.csv").set_index("method")
            self.assertTrue((a.manual + a.auto == n).all())
            self.assertTrue(
                (a.auto == a.correct + a.wrong + a.unknown + a.returns).all()
            )
            np.testing.assert_allclose(
                a.strict, 1 - a.correct / a.auto.replace(0, np.nan)
            )
            self.assertEqual(a.loc["joint", "both"], arm == "primary")
            self.assertTrue(
                a.loc[list(MODES), "mean_bound_input"].dropna().le(0.10000001).all()
            )
            self.assertTrue(a[a.index.str.startswith("vol_")].diagnostic_only.all())
            r = pd.read_csv(root / "ranking.csv")
            self.assertTrue(
                (
                    r.correct + r.wrong + r.unknown + r.returns + r["empty"] == r.events
                ).all()
            )
            self.assertTrue((r.correct <= r.available).all())

    def test_displays(self):
        for arm in ARMS:
            v = pd.read_csv(PUBLIC / arm / "displays.csv")
            for s, d in v.groupby("seq"):
                a = d.set_index("ui")
                self.assertEqual(a.loc["low", "hidden"], a.loc["foldable", "hidden"])
                self.assertTrue((a.shown + a.hidden == a.loc["full", "shown"]).all())
                self.assertTrue((a.extra + a.with_candidates == a.shown).all())
                self.assertTrue((a.manual == a.no_proposal + a.with_candidates).all())
                self.assertTrue((a.all_same_hidden == 0).all())


@skipUnless(
    os.getenv("UAVDT_NODE17_ROOT") and os.getenv("UAVDT_NODE14_ZIP"),
    "Local files required",
)
class LocalJointTests(TestCase):
    def setUp(self):
        self.base = Path(os.environ["UAVDT_NODE17_ROOT"])

    @skipUnless(os.getenv("UAVDT_NODE17_ANSWERS"), "Original response required")
    def test_real_export(self):
        for analysis in (joint_observed, joint_postreview):
            tables = analysis.summarize(
                self.base,
                self.base / "node17-review.html",
                Path(os.environ["UAVDT_NODE17_ANSWERS"]),
                Path(os.environ["UAVDT_NODE14_ZIP"]),
            )
            for k, d in tables.items():
                with self.subTest(table=k):
                    pd.testing.assert_frame_equal(
                        d.reset_index(drop=True),
                        pd.read_csv(PUBLIC / "observed" / (k + ".csv")),
                        check_dtype=False,
                        rtol=1e-8,
                        atol=1e-8,
                    )

    def test_score(self):
        for arm in ARMS:
            archive = Path(os.environ["UAVDT_NODE14_ZIP"])
            tables = run(self.base, archive, arm)
            tables.update(joint_diagnosis.run(self.base, arm, archive))
            for name, d in tables.items():
                with self.subTest(name=name, arm=arm):
                    pd.testing.assert_frame_equal(
                        d.reset_index(drop=True),
                        pd.read_csv(PUBLIC / arm / (name + ".csv")),
                        check_dtype=False,
                        rtol=1e-8,
                        atol=1e-8,
                    )

    def test_trial(self):
        ts = inputs(self.base)
        d = read_trial(self.base)
        for key, v in design(ts).items():
            pd.testing.assert_frame_equal(v, d[key])
        v = d["trial"]
        self.assertEqual(len(v), 10)
        for _, g in v.groupby("pair"):
            self.assertEqual(set(g.ui), {"fold", "full"})
            self.assertEqual(g.seq.nunique(), 1)
            self.assertEqual(g.arm.nunique(), 1)
        for t in ts.values():
            x = t["attributes"]
            self.assertTrue((x.joint_p <= x.observable + 1e-10).all())
            self.assertFalse((x.foldable & (x.original | x["first"] | ~x.manual)).any())
            self.assertTrue(
                (x.groupby(EVENT).foldable.sum() == x.groupby(EVENT).low.sum()).all()
            )
        data = payload(self.base)
        self.assertEqual(sum(len(v["prior"]) for v in data["tasks"]), 26)
        self.assertEqual(sum(v["visible"] for v in data["tasks"]), 21)
