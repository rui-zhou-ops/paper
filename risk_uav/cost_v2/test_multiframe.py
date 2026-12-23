"""Node 20 public checks and local, byte-locked reruns."""

import os, json
from pathlib import Path
from unittest import TestCase, skipUnless
from multiframe_freeze import PUBLIC, VIDEOS, frozen, read_queue, np, pd
from multiframe_eval import evaluate
from multiframe_observed import assignments
from multiframe_routing import compare as explore
from multiframe_diagnosis import history
from multiframe_trial import read_trial
from reliability_front import VIDEOS as last
from unify_front import VIDEOS as dev
from separation import digest


def read(k):
    return pd.read_csv(PUBLIC / (k + ".csv"))


class Multiframe(TestCase):
    def test_observed(self):
        s = read("observed/sensitivity").set_index("cohort")
        t = read("observed/timing")
        q = read("observed/quality")
        p = read("observed/paired").set_index("scope")
        self.assertTrue((q.n == q.same + q.different + q.unknown).all())
        self.assertTrue(
            (q.n == q.accept + q.reject + q.skip + q.uncertain + q.blue_other).all()
        )
        self.assertTrue((q.added_same + q.added_different <= q.unknown).all())
        self.assertTrue((q.false_accept <= q.different).all())
        self.assertTrue((q.missed <= q.same).all())
        self.assertTrue((t.corrected <= t.prefilled).all())
        self.assertTrue((t.prefilled <= t.groups).all())
        np.testing.assert_allclose(t.active_s, t.first_s + t.second_s)
        self.assertAlmostEqual(s.at["all", "delta_s"], p.at["both", "delta_s"])
        self.assertAlmostEqual(
            p.at["second", "delta_s"] - p.at["first", "delta_s"],
            p.at["interaction", "delta_s"],
        )
        self.assertTrue(p.permutations.eq(400).all())
        np.testing.assert_allclose(p.exact_p, p["tail"] / 400)
        for k in ["repeat", "reuse"]:
            row = t[(t.cohort == "all") & (t.ui == k)].iloc[0]
            self.assertAlmostEqual(row.active_s, s.at["all", k + "_s"])
            self.assertEqual(row.mean_position, 24.5)
            self.assertEqual(row.pages, 24)
        e = read("observed/evidence")
        self.assertEqual(e[e.cohort == "all"].n.sum(), 48)
        self.assertTrue((e.agree <= e.same + e.different).all())
        post = read("observed/repriced")
        self.assertTrue((post.checks + post.deferred == post.pool).all())
        self.assertTrue((post.same + post.different == post.known).all())
        repeat = t.query("ui=='repeat' and cohort=='all'").iloc[0]
        np.testing.assert_allclose(post.link_s, repeat.active_s / repeat.pages)
        trig = read("observed/trigger").set_index("cohort")
        self.assertEqual(trig.at["all", "pairs"], 12)
        self.assertAlmostEqual(
            trig.at["all", "interaction_s"], p.at["interaction", "delta_s"]
        )

    @skipUnless(
        os.getenv("VISDRONE_NODE20_ROOT") and os.getenv("VISDRONE_NODE20_ANSWERS"),
        "Private answers",
    )
    def test_answers(self):
        from multiframe_observed import summarize
        from multiframe_feedback import summarize as feedback

        base = Path(os.environ["VISDRONE_NODE20_ROOT"])
        output = summarize(
            base,
            base / "node20-review.html",
            Path(os.environ["VISDRONE_NODE20_ANSWERS"]),
        )
        output.update(
            feedback(
                base,
                base / "node20-review.html",
                Path(os.environ["VISDRONE_NODE20_ANSWERS"]),
            )
        )
        self.compare({"observed/" + k: v for k, v in output.items()})

    def test_restricted_design(self):
        signs = assignments()
        self.assertEqual(signs.shape, (400, 12))
        self.assertEqual(len(set(map(tuple, signs))), 400)
        self.assertTrue((signs[:, :6].sum(axis=1) == 0).all())
        self.assertTrue((signs[:, 6:].sum(axis=1) == 0).all())
        self.assertTrue((signs.sum(axis=0) == 0).all())

    def test_posthoc(self):
        d = read("transfer")
        self.assertTrue((d.extra == d.extra_same + d.extra_different).all())
        self.assertTrue((d.extra + d.window + d.unresolved == d.links).all())
        self.assertTrue((d.affected_heads <= d.extra).all())
        q = read("exploration")
        self.assertTrue(
            (q.checks == q.window + q.new_same + q.new_different + q.remaining).all()
        )
        self.assertTrue(q.groupby("pct").estimated_s.nunique().eq(1).all())
        self.assertTrue(q.groupby("pct").checks.nunique().eq(1).all())
        self.assertTrue((q.strict_same + q.strict_different <= q.window).all())

    @skipUnless(
        os.getenv("VISDRONE_NODE20_ROOT") and os.getenv("VISDRONE_NODE19_ROOT"),
        "Prior and new images",
    )
    def test_diagnosis(self):
        base = Path(os.environ["VISDRONE_NODE20_ROOT"])
        self.compare(history(base))
        self.compare(explore(base))

    def test_sample(self):
        def ids(d):
            return {s.split("_")[0] for s in d}

        self.assertFalse(ids(VIDEOS) & (ids(last) | ids(dev)))
        self.assertEqual(
            digest(PUBLIC / "roster.csv"),
            json.loads((PUBLIC / "lock.json").read_text())["roster"],
        )
        self.assertEqual(dict(zip(read("sources").seq, read("sources").frames)), VIDEOS)
        self.assertEqual(read("workload").links.sum(), 1688)
        d = read("automatic")
        self.assertEqual(len(d), 41)
        self.assertTrue(d.events.eq(read("sources").events.sum()).all())
        self.assertTrue((d.auto + d.manual == d.events).all())
        self.assertTrue((d.auto == d.correct + d.unknown + d.wrong + d.returns).all())
        np.testing.assert_allclose(d.strict, 1 - d.correct / d.auto.replace(0, np.nan))
        self.assertFalse(d.both.any())

    def test_increment(self):
        d = read("enhancement")
        self.assertTrue(
            (
                d.n
                == d.window + d.added_same + d.added_different + d.remaining + d.returns
            ).all()
        )
        self.assertTrue(d.window.ge(d.strict).all())
        x = d[d.seq == "total"].set_index("length")
        self.assertEqual(x.at["links", "n"], read("workload").links.sum())
        self.assertEqual(x.at["one", "remaining"], x.at["one", "n"])
        self.assertEqual(x.at["two", "outside"], 42)
        self.assertEqual(
            x.at["links", "window"],
            read("coverage").query("seq=='total' and role=='link'").after.iloc[0],
        )
        for col in [
            "n",
            "strict",
            "window",
            "added_same",
            "added_different",
            "remaining",
        ]:
            self.assertEqual(
                x.loc[["one", "two", "three_four", "long"], col].sum(),
                x.at["links", col],
            )
        s = read("support")
        self.assertTrue(
            (s.extra_same + s.extra_different + s.remaining == s.unknown).all()
        )
        m = read("masked")
        self.assertTrue(
            ((m.disagree <= m.supported) & (m.supported <= m.eligible)).all()
        )

    def test_scheduling(self):
        d = read("allocation")
        self.assertTrue((d.checks + d.deferred == d.pool).all())
        self.assertTrue(
            d.pool.eq(
                read("ranking").proposed.iloc[0] + read("workload").duplicates.sum()
            ).all()
        )
        self.assertTrue(d.groupby("pct").method.nunique().eq(6).all())
        self.assertTrue((d.known + d.unknown + d.returns == d.checks).all())
        l = read("layers")
        self.assertTrue(
            (
                l.strict_same
                + l.strict_different
                + l.added_window
                + l.added_multi
                + l.remaining
                + l.returns
                == l.checks
            ).all()
        )
        keys = ["pct", "method"]
        x = l[l.layer == "all"].set_index(keys)
        for col in ("checks", "strict_same", "strict_different", "s"):
            np.testing.assert_allclose(
                x[col], l[l.layer != "all"].groupby(keys)[col].sum()
            )
        np.testing.assert_allclose(x.s, d.set_index(keys).estimated_s)
        q = read("quotas")
        self.assertTrue(q.met.le(q.requested).all())

    def test_geometry(self):
        v = read("scene")
        self.assertTrue((v.original - v.after == v.lost_ids - v.gained_ids).all())
        self.assertTrue(
            (v.original - v.after == v.lost_matches - v.added_matches).all()
        )
        for _, g in read("fusion").groupby("group"):
            self.assertEqual(g.observations.nunique(), 1)
            self.assertEqual((g.matched + g.loss - g.gain).nunique(), 1)

    def compare(self, tables):
        for name, table in tables.items():
            with self.subTest(name=name):
                pd.testing.assert_frame_equal(
                    table.reset_index(drop=True),
                    read(name),
                    check_dtype=False,
                    atol=1e-8,
                    rtol=1e-8,
                )

    @skipUnless(os.getenv("VISDRONE_NODE20_ROOT"), "Private origins")
    def test_local(self):
        base = Path(os.environ["VISDRONE_NODE20_ROOT"])
        t = frozen(base)
        q = read_queue(base)
        self.assertEqual(len(t["scores"]), read("workload").links.sum())
        self.assertEqual(len(q["pool"]), 588)
        for _, d in q["allocation"].groupby(["seq", "pct", "method"]):
            self.assertEqual(len(set(d.i) | set(d.j)), len(d) * 2)
            self.assertLessEqual(d.price.sum() * 1000, d.cap_ms.iloc[0] + 1e-7)
        v = read_trial(base)["trial"]
        self.assertFalse(v.item.duplicated().any())
        self.assertEqual(len(set(zip(v.seq, v.target)) | set(zip(v.seq, v.other))), 72)
        self.assertTrue(v.groupby("ui").item.mean().eq(24.5).all())
        for _, g in v.groupby((v.item - 1) // 24):
            self.assertEqual(g.iloc[::4].ui.eq("reuse").sum(), 3)
        self.compare(evaluate(base))
