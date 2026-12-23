"""Consistency checks on the real public aggregates and optional local evidence."""

from pathlib import Path
import json
import os
from unittest import TestCase, skipUnless

import numpy as np
import pandas as pd
from reliability_freeze import frozen, PUBLIC, digest, EVENT
from reliability_front import VIDEOS
from unify_front import VIDEOS as DEVELOPMENT
from reliability_tasks import read_trial
import reliability_eval
import reliability_fusion
import reliability_diagnosis
import reliability_feedback
import reliability_observed


def read(name):
    return pd.read_csv(PUBLIC / (name + ".csv"))


class Reliability(TestCase):
    def test_observed(self):
        d = read("observed/paired").set_index("scope")
        t = read("observed/timing").pivot(
            index="scope", columns="ui", values="active_s"
        )
        np.testing.assert_allclose(d.delta_s, t.reuse - t.repeat)
        np.testing.assert_allclose(d.swap_p, d["tail"] / d.swaps)
        self.assertAlmostEqual(
            d.at["both", "delta_s"],
            d.at["first", "delta_s"] + d.at["second", "delta_s"],
        )
        v = read("observed/sensitivity").set_index("cohort")
        np.testing.assert_allclose(v.interaction_s, v.second_s - v.first_s)
        self.assertAlmostEqual(v.at["all", "both_s"], d.at["both", "delta_s"])
        q = read("observed/quality")
        self.assertTrue((q.same + q.different + q.unknown + q.returns == q.n).all())
        self.assertTrue(
            (
                q.accepted + q.rejected + q.unavailable + q.invalid + q.uncertain == q.n
            ).all()
        )
        self.assertTrue((q.added_same + q.added_different <= q.unknown).all())
        self.assertEqual(q[q.role == "all"].n.sum(), 32)
        self.assertEqual(
            q[q.role == "overlap"].accepted.sum(),
            read("observed/identity").approved_overlaps.sum(),
        )
        f = read("observed/scene")
        self.assertTrue((f.original - f.after == f.lost_ids - f.gained_ids).all())
        self.assertAlmostEqual(
            read("observed/rates").total_ms.sum() / 1000, t.at["both", "repeat"]
        )
        a = read("observed/repriced")
        self.assertTrue((a.checks + a.deferred == a.pool).all())

    @skipUnless(
        os.getenv("VISDRONE_NODE19_ROOT") and os.getenv("VISDRONE_NODE19_ANSWERS"),
        "Private answers",
    )
    def test_answers(self):
        base = Path(os.environ["VISDRONE_NODE19_ROOT"])
        for mod in (reliability_observed, reliability_feedback):
            out = mod.summarize(
                base,
                base / "node19-review.html",
                Path(os.environ["VISDRONE_NODE19_ANSWERS"]),
            )
            self.compare({"observed/" + k: d for k, d in out.items()})

    def test_population(self):
        self.assertFalse(
            {s.split("_")[0] for s in VIDEOS} & {s.split("_")[0] for s in DEVELOPMENT}
        )
        self.assertEqual(
            json.loads((PUBLIC / "lock.json").read_text())["roster"],
            digest(PUBLIC / "roster.csv"),
        )
        x = read("sources")
        self.assertEqual(dict(zip(x.seq, x.frames)), VIDEOS)
        a = read("automatic").set_index("method")
        self.assertTrue((a.auto + a.manual == x.events.sum()).all())
        self.assertTrue((a.correct + a.wrong + a.returns + a.unknown == a.auto).all())
        np.testing.assert_allclose(a.strict, 1 - a.correct / a.auto.replace(0, np.nan))
        self.assertFalse(a.both.any())
        q = read("risk_floor")
        self.assertTrue((q.within_10 <= q.within_20).all())
        self.assertTrue((q.within_20 <= q.eligible).all())
        self.assertEqual(q[q.method == "calibrated"].within_10.sum(), 0)
        self.assertEqual(a.at["calibrated", "auto"], 0)

    def test_scores(self):
        c = read("calibration")
        d = read("bins")
        total = c[(c.seq == "total") & (c.task == "strict")].set_index("method")
        self.assertTrue(total.n.eq(read("workload").links.sum()).all())
        self.assertEqual(d["count"].sum(), total.n.iloc[0])
        self.assertAlmostEqual(
            np.average(abs(d.probability - d.confirmed), weights=d["count"]),
            total.at["calibrated", "ece"],
        )
        for scores in [c, read("localization")]:
            for _, g in scores.groupby(["task", "method"]):
                v = g[g.seq != "total"]
                row = g[g.seq == "total"].iloc[0]
                self.assertEqual(row.n, v.n.sum())
                self.assertEqual(row.positive, v.positive.sum())
                for k in ("brier", "logloss", "mean"):
                    self.assertAlmostEqual(np.average(v[k], weights=v.n), row[k])
        self.assertTrue(
            read("localization")
            .query("seq=='total'")
            .n.eq(read("sources").boxes.sum())
            .all()
        )

    def test_evidence(self):
        c = read("coverage")
        self.assertTrue(
            (c.original + c.added_same + c.added_different == c.after).all()
        )
        self.assertTrue((c.after + c.unresolved == c.n).all())
        self.assertTrue((c.testable <= c.original).all())
        self.assertTrue((c.secondary_disagree <= c.testable).all())
        v = c[c.seq == "total"].set_index("role")
        self.assertEqual(
            v.at["link", "original"],
            read("calibration").query("task=='identity' and seq=='total'").n.iloc[0],
        )
        self.assertEqual(
            v.at["overlap", "n"],
            read("overlap").query("seq=='total' and group=='all'").pairs.iloc[0],
        )

    def test_fusion(self):
        q = read("fusion")
        for name, g in q.groupby("group"):
            reference = g.set_index("method").loc["separate"]
            self.assertTrue(g.observations.eq(reference.observations).all())
            self.assertTrue(g.pairs.eq(reference.pairs).all())
            self.assertTrue((g.matched + g.loss - g.gain == reference.matched).all())
            self.assertTrue((g.fully_merged <= g.touched).all())
            self.assertTrue((g.excess + g.matched == g.boxes).all())
            self.assertTrue(
                g.boxes.between(reference.observations, reference.boxes).all()
            )
        check = read("geometry")
        pd.testing.assert_frame_equal(
            check,
            q.merge(
                check[["group", "method"]],
                on=["group", "method"],
                validate="one_to_one",
            )[check.columns],
        )
        strata = q[q.group.str.contains("strict_|extra_")].groupby("method")
        for col in ("observations", "boxes", "matched", "pairs", "loss", "gain"):
            pd.testing.assert_series_equal(
                strata[col].sum(),
                q[q.group == "all"].set_index("method")[col].sort_index(),
            )
        s = read("scene")
        self.assertTrue((s.original - s.after == s.lost_ids - s.gained_ids).all())
        self.assertTrue(
            (s.original - s.after == s.lost_matches - s.added_matches).all()
        )
        self.assertEqual(s[s.seq == "total"].frames.nunique(), 1)

    def test_budget(self):
        a = read("allocation")
        self.assertTrue((a.checks + a.deferred == a.pool).all())
        self.assertTrue((a.unknown + a.returns + a.known == a.checks).all())
        self.assertTrue((a.known == a.same + a.different).all())
        self.assertTrue(a.groupby("pct").method.nunique().eq(5).all())
        self.assertTrue(
            a.pool.eq(
                read("ranking").proposed.iloc[0] + read("workload").duplicates.sum()
            ).all()
        )

    def test_diagnostics(self):
        v = read("coverage_gap")
        self.assertTrue(
            (
                v.unknown
                == v.additional_same + v.additional_different + v.still_unknown
            ).all()
        )
        self.assertTrue(v.required_same_for_pooled_10.ge(0).all())
        d = read("unresolved")
        for (unit, side), g in d.groupby(["unit", "side"]):
            self.assertTrue(g.total.eq(g.n.sum()).all())
            if unit == "incidences":
                self.assertEqual(
                    g.n.sum(),
                    read("coverage")
                    .query("role=='link' and seq=='total'")
                    .unresolved.iloc[0],
                )
        c = (
            read("calibration")
            .query("task=='strict' and seq=='total'")
            .set_index("method")
        )
        for r in read("sensitivity").itertuples():
            self.assertAlmostEqual(
                r.pooled, c.at[r.method, "brier"] - c.at[r.control, "brier"]
            )

    def compare(self, tables):
        for k, v in tables.items():
            with self.subTest(name=k):
                pd.testing.assert_frame_equal(
                    v.reset_index(drop=True),
                    read(k),
                    check_dtype=False,
                    rtol=1e-8,
                    atol=1e-8,
                )

    @skipUnless(os.getenv("VISDRONE_NODE19_ROOT"), "Private holdout")
    def test_locked(self):
        base = Path(os.environ["VISDRONE_NODE19_ROOT"])
        t = frozen(base)
        self.assertEqual(len(t["review"]), len(t["attributes"]))
        self.assertEqual(len(t["review"]) - len(t["review18"]), 6)
        self.assertEqual(len(t["review"].drop_duplicates(EVENT)), 876)
        for m in ("separate", "calibrated"):
            x = t["attributes"]
            np.testing.assert_allclose(
                x[m + "_p"], x[m + "_identity"] * x[m + "_known"], atol=1e-9
            )
        v = read_trial(base)["trial"]
        self.assertTrue(v.groupby(["pair", "ui"]).position.sum().eq(3).all())
        self.assertEqual(v.groupby(["pair", "ui"]).target.nunique().max(), 1)
        self.assertEqual(len(set(zip(v.seq, v.target)) | set(zip(v.seq, v.other))), 48)
        self.assertEqual(v.seq.nunique(), 6)
        self.compare(reliability_eval.evaluate(base))
        self.compare(reliability_fusion.evaluate(base))
        self.compare(reliability_diagnosis.evaluate(base))
