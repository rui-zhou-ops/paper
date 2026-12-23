"""Regression tests for the fixed historical cohort, exact design and held-out evaluation."""

import os, json
from unittest import TestCase, skipUnless
from pathlib import Path
from itertools import product
from effort_model import development, history, STATIC, AFTER
from effort_freeze import frozen, read_queue, evaluate, VIDEOS, PUBLIC, np, pd
from effort_trial import read_trial
from effort_exact import blocks, weights, quarter
from multiframe_source import VIDEOS as used20
from reliability_front import VIDEOS as used19
from unify_front import VIDEOS as used18
from separation import digest


def read(name):
    return pd.read_csv(PUBLIC / (name + ".csv"))


class Effort(TestCase):
    def test_real_aggregates(self):
        p = read("observed/efficacy").set_index("scope")
        t = read("observed/timing").set_index("ui")
        q = read("observed/quality")
        v = read("observed/validation")
        self.assertEqual(t.pages.sum(), 48)
        self.assertEqual(t.groups.sum(), 24)
        self.assertEqual(read("observed/strata").groups.sum(), 24)
        np.testing.assert_allclose(p.exact_p, p.numerator / p.denominator)
        np.testing.assert_allclose(p.delta_s, p.reuse_mean - p.repeat_mean)
        np.testing.assert_allclose(t.active_s, t.commit_s + t.revisit_s + t.second_s)
        self.assertAlmostEqual(
            p.at["second", "delta_s"],
            t.at["reuse", "second_mean_s"] - t.at["repeat", "second_mean_s"],
        )
        self.assertTrue((t.corrected <= t.prefilled).all())
        self.assertEqual(q[q.scope == "second"].n.sum(), 24)
        self.assertTrue((q.n == q.same + q.different + q.unknown).all())
        self.assertTrue(
            (q.n == q.accept + q.reject + q.skip + q.uncertain + q.blue_other).all()
        )
        self.assertTrue((q.false_accept <= q.different).all())
        self.assertTrue((q.missed <= q.same).all())
        np.testing.assert_allclose(v[v.scope == "all"].actual_s, t.active_s.sum())
        np.testing.assert_allclose(v[v.scope == "second"].actual_s, t.second_s.sum())
        a = read("observed/adjustment")
        np.testing.assert_allclose(
            a.predicted_gap + a.residual_gap,
            p.at["second", "delta_s"],
            rtol=1e-7,
            atol=1e-8,
        )

        ci = read("observed/interval").iloc[0]
        self.assertAlmostEqual(ci.p_zero, p.at["second", "exact_p"])
        self.assertTrue(
            ci.p_below < 0.05 <= ci.p_lower and ci.p_above < 0.05 <= ci.p_upper
        )
        for prefix, key in [("", "development"), ("observed/", "validation")]:
            x = (
                read(prefix + key)
                .query("scope=='second' and model=='updated'")
                .set_index("split")
            )
            y = read(prefix + "ablation").query("model=='both'").set_index("split")
            np.testing.assert_allclose(
                x[["mae", "rho", "brier"]], y.loc[x.index, ["mae", "rho", "brier"]]
            )

    @skipUnless(
        os.getenv("VISDRONE_NODE21_ROOT") and os.getenv("VISDRONE_NODE21_ANSWERS"),
        "Real trial",
    )
    def test_real_replay(self):
        import effort_observed, effort_feedback, effort_ablation, effort_interval
        from effort_exact import exact

        root = Path(os.environ["VISDRONE_NODE21_ROOT"])
        answers = Path(os.environ["VISDRONE_NODE21_ANSWERS"])
        self.check(effort_ablation.summarize(root))
        self.check(
            {
                "observed/" + k: v
                for k, v in effort_ablation.summarize(root, answers).items()
            }
        )
        for mod in (effort_observed, effort_feedback, effort_interval):
            tables = mod.summarize(
                root,
                root / "node21-review.html",
                Path(os.environ["VISDRONE_NODE21_ANSWERS"]),
            )
            self.check({"observed/" + k: v for k, v in tables.items()})

        # Independently verify the interval edges by direct shifts of the real times.
        _, g = effort_observed.verify(root, root / "node21-review.html", answers)
        ci = read("observed/interval").iloc[0]
        lo, hi = round(ci.lower_s * 1000), round(ci.upper_s * 1000)
        shifts = np.array([lo - ci.step_ms, lo, 0, hi, hi + ci.step_ms], dtype=np.int64)
        z = g.reuse.to_numpy(dtype=np.int64)
        y = g.second_ms.to_numpy()[:, None] - z[:, None] * shifts
        num, mass = exact(g.stratum.tolist(), z, y)
        np.testing.assert_allclose(
            num / mass, [ci.p_below, ci.p_lower, ci.p_zero, ci.p_upper, ci.p_above]
        )

    def test_cohort(self):
        self.assertTrue(
            set(STATIC + AFTER).isdisjoint(
                {"active", "seconds", "valid", "human", "audit", "original", "reused"}
            )
        )
        h = read("history")
        self.assertEqual(h.n.sum(), 76)
        self.assertAlmostEqual(h.active_s.sum(), 432.977)
        for (_, _, _), g in read("development").groupby(["split", "scope", "n"]):
            self.assertEqual(g.actual_s.nunique(), 1)
            self.assertTrue((g.rmse + 1e-8 >= g.mae).all())
            self.assertTrue(g.brier.between(0, 1).all())
            np.testing.assert_allclose(
                g.actual_s + g.bias * g.n, g.predicted_s, atol=1e-6
            )
            self.assertEqual(len(g), 5)

    def test_heldout(self):
        def cameras(v):
            return {s.split("_")[0] for s in v}

        self.assertFalse(
            cameras(VIDEOS) & (cameras(used18) | cameras(used19) | cameras(used20))
        )
        self.assertEqual(
            json.loads((PUBLIC / "lock.json").read_text())["roster"],
            digest(PUBLIC / "roster.csv"),
        )
        v = read("sources")
        self.assertEqual(dict(zip(v.seq, v.frames)), VIDEOS)
        a = read("automatic")
        self.assertEqual(len(a), 41)
        self.assertTrue((a.auto + a.manual == v.events.sum()).all())
        self.assertTrue((a.correct + a.wrong + a.unknown + a.returns == a.auto).all())
        np.testing.assert_allclose(a.strict, 1 - a.correct / a.auto.replace(0, np.nan))
        self.assertFalse(a.both.any())
        self.assertEqual(read("workload").links.sum(), 1581)
        d = read("enhancement")
        self.assertTrue(
            (
                d.window + d.added_same + d.added_different + d.returns + d.remaining
                == d.n
            ).all()
        )
        q = read("allocation")
        self.assertTrue((q.checks + q.deferred == q.pool).all())
        self.assertTrue(q.groupby("pct").method.nunique().eq(6).all())

    def test_design(self):
        # Verify path masses independently with combinatorial indices only, no reviewer outcomes.
        self.assertEqual([quarter(i) for i in range(-2, 3)], [3, 3, 2, 1, 1])
        strata = ["a", "b", "b", "a", "b", "b", "a", "a"]
        n = len(strata)
        found = {}
        for w, k, mask in blocks(strata, (1 << np.arange(n))[:, None]):
            for prob, count, code in zip(w, k, mask[:, 0]):
                self.assertEqual(int(code).bit_count(), count)
                found[int(code)] = int(prob)
        self.assertEqual(len(found), 2**n)
        self.assertEqual(sum(found.values()), 4**n)
        for path in product([0, 1], repeat=n):
            q = weights(strata, path)
            mass = np.prod(np.where(path, q, 4 - q))
            code = sum(1 << i for i, v in enumerate(path) if v)
            self.assertEqual(found[code], mass)
            self.assertEqual(found[code], found[2**n - 1 - code])

    def check(self, tables):
        for k, d in tables.items():
            with self.subTest(table=k):
                pd.testing.assert_frame_equal(
                    d.reset_index(drop=True),
                    read(k),
                    check_dtype=False,
                    atol=1e-8,
                    rtol=1e-8,
                )

    @skipUnless(os.getenv("VISDRONE_NODE21_ROOT"), "Private video and historical pages")
    def test_private(self):
        root = Path(os.environ["VISDRONE_NODE21_ROOT"])
        t = frozen(root)
        q = read_queue(root)
        self.assertEqual(len(t["attributes"]), 1581)
        self.assertEqual(len(q["pool"]), 359)
        trial = read_trial(root)
        v = trial["trial"]
        self.assertTrue(v.ui.eq("pending").all())
        self.assertEqual(len(set(zip(v.seq, v.target)) | set(zip(v.seq, v.other))), 72)
        p = trial["potential"]
        self.assertEqual(len(p), 96)
        self.assertTrue(p[p.second == 0].groupby("item").ridge.nunique().eq(1).all())
        d = history(root)
        self.assertFalse(set(d.seq) & set(VIDEOS))
        self.check(development(d))
        self.check(evaluate(root))
