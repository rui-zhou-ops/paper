"""Public checks and optional private replay for the expanded cohort."""

from pathlib import Path
from tempfile import TemporaryDirectory
from io import StringIO
from itertools import product
import os, json, unittest

import pandas as pd
import numpy as np


PUBLIC = Path(__file__).parent / "results/expanded"
BASE = os.getenv("VISDRONE_NODE25_ROOT")
OLD = os.getenv("VISDRONE_NODE24_ROOT")
ANSWERS = os.getenv("VISDRONE_NODE25_ANSWERS")


def read(name):
    return pd.read_csv(PUBLIC / (name + ".csv"))


class TestExpanded(unittest.TestCase):
    def check(self, folder, tables):
        for name, x in tables.items():
            with self.subTest(folder=folder, table=name):
                pd.testing.assert_frame_equal(
                    pd.read_csv(StringIO(x.to_csv(index=False))),
                    read(folder + "/" + name),
                    check_dtype=False,
                    rtol=1e-7,
                    atol=1e-8,
                )

    def test_disjoint(self):
        from expanded_source import OLD as used, videos

        m = videos()
        ids = {int(k[3:10]) for k in m}
        self.assertEqual(len(ids), 8)
        self.assertTrue(ids.isdisjoint(used))
        self.assertEqual(sum(m.values()), 5167)
        self.assertTrue(all(501 <= n <= 800 for n in m.values()))
        for k in ["netcost/analysis/by_video", "holdout/roster"]:
            prev = pd.read_csv(PUBLIC.parent / (k + ".csv"))
            self.assertTrue(ids.isdisjoint(prev.seq.str[3:10].astype(int)))

    def test_exact_combinatorics(self):
        from expanded_trial import exact

        # Integer identities, not participant data.
        for d in [[0, 0, 0], [0, -2, 1, 1, 2, 3], [9, -2, 4, 7, 6, 1], [3, -3]]:
            tail = sum(
                abs(sum(s * x for s, x in zip(sign, d))) >= abs(sum(d))
                for sign in product([-1, 1], repeat=len(d))
            )
            self.assertEqual(exact(d), (tail, 2 ** len(d)))
        self.assertEqual(exact(np.ones(48, dtype=int)), (2, 2**48))
        self.assertEqual(exact(np.zeros(48, dtype=int)), (2**48, 2**48))

    @unittest.skipUnless(
        OLD and (Path(OLD) / "node24-review.json").exists(), "historical real export"
    )
    def test_previous_time(self):
        from holdout_trial import trial
        from expanded_trial import exact

        root = Path(OLD)
        v = trial(root).drop_duplicates("group")
        visits = json.loads(
            (root / "node24-review.json").read_text(encoding="utf-8-sig")
        )["rows"]
        v["elapsed"] = [
            sum(r["active"] for r in visits if r["k"] == k - 1) for k in v.group
        ]
        m = v.pivot(index="block", columns="arm", values="elapsed")
        self.assertEqual(
            exact(np.r_[m.score_stop - m.score_full, m.joint_stop - m.joint_full]),
            (4170, 65536),
        )
        self.assertEqual(
            exact(np.r_[m.joint_full - m.score_full, m.joint_stop - m.score_stop]),
            (46688, 65536),
        )

    def test_sessions(self):
        design = read("design")
        self.assertTrue((design.events == 8 * design.blocks).all())
        self.assertTrue(design.events.between(8, 32).all())
        self.assertTrue((design.enriched % 8 == 0).all())
        self.assertTrue((design.edges % 8 == 0).all())
        self.assertEqual(design.page_sha256.nunique(), len(design))
        self.assertTrue(design.page_sha256.str.fullmatch("[0-9a-f]{64}").all())
        q = read("coverage/reference").query("subset=='trial' and length=='all'")
        self.assertTrue(q.events.eq(design.events.sum()).all())
        self.assertTrue(q.edges.eq(design.edges.sum()).all())

    def test_prior(self):
        q = read("prior/reference").query("length=='all'")
        self.assertEqual(q.query("subset=='all'").known.tolist(), [843, 928, 994, 1002])
        self.assertEqual(q.query("subset=='trial'").known.tolist(), [69, 75, 75, 75])

    @unittest.skipUnless(OLD, "node 24 private inputs")
    def test_previous_reference(self):
        from expanded_reference import report

        self.check("prior", report(Path(OLD), historical=True))

    @unittest.skipUnless(BASE, "private replay")
    def test_design(self):
        from expanded_eval import inputs, trial
        from holdout_model import predict, load_fitted
        from expanded_freeze import seal, read_locked
        from expanded_trial import CELLS

        b = Path(BASE)
        t, p = inputs(b)
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "pred"
            seal(predict(t, load_fitted(b.parent / "node24" / "fit")), dest)
            read_locked(dest, PUBLIC / "pred")
        r = trial(b)
        g = r.drop_duplicates(["session", "group"])
        ids = list(zip(g.seq, g.target)) + list(zip(r.seq, r.other))
        self.assertEqual(len(ids), len(set(ids)))
        auto = p["choices"].query("method=='net'")
        self.assertTrue(set(zip(g.seq, g.target)).isdisjoint(zip(auto.seq, auto.new)))
        self.assertEqual(len(g), 8 * g.block.nunique())
        for _, d in g.groupby("block"):
            cells = {(*row.arm.split("_"), row.check) for row in d.itertuples()}
            self.assertEqual(set(CELLS), cells)
            self.assertEqual(d.potential.nunique(), 1)
        self.assertTrue(
            r.groupby(["block", "arm", "check"])
            .size()
            .groupby(level=0)
            .nunique()
            .eq(1)
            .all()
        )
        for _, d in g.groupby("session"):
            self.assertEqual(sorted(d.qa), list(range(1, len(d) + 1)))
            self.assertEqual(sorted(d.group), sorted(d.qa))
        self.assertTrue((r.position >= 1).all())
        self.assertTrue(
            (
                r.groupby(["session", "group"]).card.nunique()
                == r.groupby(["session", "group"]).size()
            ).all()
        )

    @unittest.skipUnless(BASE, "private page materials")
    def test_pages(self):
        from expanded_review import build, trial
        from separation import digest

        b = Path(BASE)
        with TemporaryDirectory() as temp:
            for s in trial(b).session.unique():
                file = Path(temp) / f"node25-review-{s}.html"
                build(b, file, int(s))
                self.assertEqual(digest(file), digest(b / "pages" / file.name))

    def test_choices(self):
        s = read("analysis/summary").set_index("method")
        v = read("analysis/by_video")
        r = read("roster")
        self.assertEqual(v.seq.nunique(), 8)
        self.assertEqual(r.frames.sum(), 5167)
        self.assertTrue(s.events.eq(r.events.sum()).all())
        self.assertTrue((v.auto + v.manual == v.events).all())
        self.assertTrue((v.auto == v.correct + v.unknown + v.wrong + v.returns).all())
        self.assertTrue((v.correct == v.direct + v.skips).all())
        self.assertTrue(v.loc[v.auto == 0, "strict"].isna().all())
        self.assertTrue(
            (
                v.predicted_loss.dropna()
                <= v.loc[v.predicted_loss.notna(), "budget"] + 1e-7
            ).all()
        )
        self.assertTrue(
            (
                s.passes == (s.strict.le(0.10) & s.manual.lt(s.at["fixed2", "manual"]))
            ).all()
        )
        for field in [
            "events",
            "auto",
            "correct",
            "direct",
            "skips",
            "wrong",
            "unknown",
            "returns",
            "manual",
        ]:
            np.testing.assert_array_equal(
                v.groupby("method")[field].sum().sort_index(), s[field].sort_index()
            )
        np.testing.assert_allclose(s.strict, 1 - s.correct / s.auto)
        auto = read("legacy/automatic").set_index("method")
        self.assertEqual(len(auto), 41)
        self.assertEqual(read("legacy/allocation").method.nunique(), 6)
        for method in ["fixed2", "score", "fixed_volume"]:
            for k in ["auto", "correct", "unknown", "wrong", "returns", "manual"]:
                self.assertEqual(auto.at[method, k], s.at[method, k])

    def test_references(self):
        opportunity = read("diagnostics/opportunity")
        self.assertTrue(
            (
                opportunity.joint - opportunity.score
                == opportunity.gained - opportunity.lost
            ).all()
        )
        for _, u in opportunity.groupby("subset"):
            a = u.set_index("layer").drop(columns="subset")
            self.assertTrue((a.loc["all"] == a.loc["priority"] + a.loc["other"]).all())
        followup = read("diagnostics/followup")
        self.assertTrue(
            (
                followup.strict_unknown
                == followup.same + followup.different + followup.unresolved
            ).all()
        )
        s = read("analysis/summary").set_index("method")
        for row in followup.itertuples():
            self.assertEqual(s.at[row.method, "unknown"], row.strict_unknown)
        v = read("coverage/reference")
        self.assertTrue((v.known == v.same + v.different).all())
        self.assertTrue((v.edges == v.known + v.returns + v.unknown).all())
        for _, d in v.groupby(["subset", "length"]):
            self.assertEqual(
                d.rule.tolist(), ["original", "window", "enhanced", "limited"]
            )
            self.assertTrue(
                d.known.is_monotonic_increasing and d.complete.is_monotonic_increasing
            )
        m = read("coverage/masked")
        self.assertTrue((m.new + m.prior <= m.eligible).all())
        self.assertTrue((m.new_conflicts <= m.new).all())

    @unittest.skipUnless(BASE, "private references")
    def test_private_scores(self):
        from expanded_eval import evaluation, legacy
        from expanded_reference import report

        for folder, func in [
            ("analysis", evaluation),
            ("legacy", legacy),
            ("coverage", report),
        ]:
            self.check(folder, func(Path(BASE)))

    @unittest.skipUnless(BASE and ANSWERS, "complete private exports")
    def test_actual(self):
        from expanded_observed import summarize

        b = Path(BASE)
        res = summarize(b, b / "pages", Path(ANSWERS))
        self.check("observed", res)
        timing = res["timing"]
        self.assertAlmostEqual(timing.active_s.sum(), res["totals"].total_s.sum())
        q = res["quality"]
        self.assertTrue((q.accepted == q.direct + q.unknown + q.skip + q.wrong).all())
        self.assertTrue((q.available == q.direct + q.missed).all())
        for _, v in res["effects"].groupby("factor"):
            self.assertAlmostEqual(
                v.query("stage=='total'").delta_s.iloc[0],
                v.query("stage!='total'").delta_s.sum(),
            )
