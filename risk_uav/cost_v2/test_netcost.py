"""Checks on public tables, solver comparisons and optional private replay."""

import os
import unittest
from pathlib import Path
from itertools import combinations
import pandas as pd
import numpy as np

PUBLIC = Path(__file__).parent / "results/netcost"
ROOT = os.getenv("VISDRONE_NODE23_ROOT")
ANSWERS = os.getenv("VISDRONE_NODE23_ANSWERS")


def read(name):
    return pd.read_csv(PUBLIC / (name + ".csv"))


class TestNetCost(unittest.TestCase):
    def test_retained(self):
        t = read("analysis/automatic")
        self.assertEqual(len(t), 4 * 41)
        a = read("analysis/allocation")
        self.assertEqual(a.groupby("node").method.nunique().tolist(), [5, 6, 6, 6])
        v = read("analysis/summary")
        q = v[
            v.method.isin(["fixed2", "score", "fixed_volume"]) & v.node.ne("all")
        ].copy()
        q["node"] = q.node.astype(int)
        for col in ["auto", "manual", "unknown", "wrong", "returns", "correct"]:
            z = q.merge(t, on=["node", "method"], validate="one_to_one")
            np.testing.assert_array_equal(z[col + "_x"], z[col + "_y"])
        j = read("analysis/previous").query("seq=='total' and method=='joint'")
        z = v.query("node!='all' and method=='joint22'")
        for col in ["auto", "correct", "unknown", "direct"]:
            np.testing.assert_array_equal(j[col], z[col])

    def test_accounting(self):
        v = read("analysis/by_video")
        w = read("analysis/summary").query("node=='all'").set_index("method")
        self.assertEqual(v.seq.nunique(), 24)
        self.assertTrue(
            {126, 307, 289, 239, 352}.isdisjoint(v.seq.str[3:10].astype(int))
        )
        self.assertTrue(w.events.eq(2181).all())
        self.assertTrue((v.auto + v.manual == v.events).all())
        self.assertTrue((v.auto == v.correct + v.unknown + v.wrong + v.returns).all())
        self.assertTrue((v.correct == v.direct + v.skips).all())
        self.assertTrue(v.loc[v.auto == 0, "strict"].isna().all())
        self.assertTrue(
            (
                v.predicted_loss.dropna()
                <= v.budget.loc[v.predicted_loss.notna()] + 1e-7
            ).all()
        )
        self.assertTrue((v.passes == (v.strict.le(0.1) & v.vs_fixed.gt(0))).all())
        for col in [
            "events",
            "auto",
            "direct",
            "wrong",
            "unknown",
            "manual",
            "returns",
            "fee_s",
            "net_proxy_s",
        ]:
            np.testing.assert_allclose(
                v.groupby("method")[col].sum().sort_index(),
                w[col].sort_index(),
                atol=1e-5,
            )
        np.testing.assert_allclose(w.strict, 1 - w.correct / w.auto)
        np.testing.assert_allclose(w.net_proxy_s, w.fee_s - w.return_proxy_s)
        self.assertEqual(w.loc["net", "unknown"], 7)

    def test_calibration(self):
        x = read("analysis/calibration")
        z = x.query("node=='all' and subset=='eligible'")
        self.assertTrue(z.n.eq(5510).all())
        np.testing.assert_allclose(z.gap, z.p - z.rate, atol=1e-8)
        self.assertTrue((z.ece >= z.gap.abs() - 1e-8).all())
        y = x.query("node=='all' and subset=='raw_high' and target=='direct'")
        self.assertEqual(y.n.nunique(), 1)
        self.assertEqual(y.matches.nunique(), 1)
        self.assertTrue((y.n == 86).all())

    def test_scope(self):
        a = read("analysis/scope")
        self.assertTrue((a.events >= a.supported).all())
        for method in ["score", "raw", "scene"]:
            self.assertTrue((a.supported >= a[method + "_hit"]).all())
            self.assertTrue((a.edges - a.events >= a[method + "_defer"]).all())
        c = read("analysis/ceilings")
        self.assertTrue(c.direct.le(c.strict_ok).all())
        for col in ["strict_ok", "direct"]:
            np.testing.assert_array_equal(
                c[col + "_cap"], np.minimum(c.events, c[col] * 10 // 9)
            )

    def test_seconds(self):
        x = read("analysis/clocks").query("held=='all'")
        self.assertTrue(x.n.eq(172).all())
        np.testing.assert_allclose(x.actual, 985.788)
        np.testing.assert_allclose(x.estimate - x.actual, x.bias, atol=1e-5)
        self.assertTrue((x.mae <= x.rmse).all())

    def check(self, folder, tables):
        for key, z in tables.items():
            t = read(folder + "/" + key)
            with self.subTest(name=key):
                self.assertEqual(z.shape, t.shape)
                self.assertEqual(list(z), list(t))
                for col in z:
                    if pd.api.types.is_numeric_dtype(t[col]):
                        np.testing.assert_allclose(
                            z[col].to_numpy(float),
                            t[col].to_numpy(float),
                            rtol=1e-7,
                            atol=1e-8,
                        )
                    else:
                        self.assertEqual(
                            z[col].fillna("").astype(str).tolist(),
                            t[col].fillna("").astype(str).tolist(),
                        )

    @unittest.skipUnless(ROOT, "private histories")
    def test_replay(self):
        from netcost_eval import run

        self.check("analysis", run(Path(ROOT)))

    @unittest.skipUnless(ROOT, "private historical predictions")
    def test_optimum(self):
        from netcost_data import cohorts
        from netcost_model import nested, inputs
        from netcost_opt import graphs, solve
        from threadpoolctl import threadpool_limits

        data = cohorts(Path(ROOT))
        checked = 0
        with threadpool_limits(limits=1):
            for i, v in nested(data):
                t, x = data[i]
                f = inputs(x)[["seq", "start", "new", "old"]].assign(
                    gamma=1.0, mean=1.0
                )
                graph = graphs(t, v, f)["scene"]
                for _, g in graph.groupby("seq"):
                    if not 1 <= len(g) <= 13:
                        continue
                    chosen = solve(g, "net", 0.10, 0, 1)
                    best = 0
                    p = g.p.to_numpy()
                    old = g.old.to_numpy()
                    new = g.new.to_numpy()
                    for k in range(1, len(g) + 1):
                        for ix in combinations(range(len(g)), k):
                            j = list(ix)
                            if (
                                len(set(old[j])) == len(set(new[j])) == k
                                and p[j].sum() >= 0.9 * k - 1e-8
                            ):
                                best = max(best, p[j].sum())
                    self.assertAlmostEqual(chosen.p.sum(), best, places=6)
                    checked += 1
        self.assertGreater(checked, 2)

    @unittest.skipUnless(
        ROOT and ANSWERS and Path(ANSWERS).is_file(), "private pilot export"
    )
    def test_observed(self):
        from netcost_observed import summarize

        base = Path(ROOT)
        result = summarize(base, base / "node23-review.html", Path(ANSWERS))
        t = result["timing"].query("layer=='all'")
        p = result["paired"].set_index("endpoint")
        np.testing.assert_allclose(t.evidence_s + t.other_s, t.active_s)
        u = t.query("stage=='total'").set_index("arm")
        self.assertAlmostEqual(
            u.loc["joint", "per_event_s"] - u.loc["score", "per_event_s"],
            p.loc["total", "mean_delta_s"],
        )
        self.assertAlmostEqual(
            p.iloc[1:4].mean_delta_s.sum(), p.loc["total", "mean_delta_s"]
        )
        self.assertTrue((p.paths == 120).all())
        np.testing.assert_allclose(p.p, p["tail"] / 120)
        q = result["quality"]
        self.assertTrue((q.n == q.choices + q.omitted + q.target_stop).all())
        self.assertTrue(
            (q.accepted == q.supported + q.wrong + q.skip + q.unknown_link).all()
        )
        self.assertTrue((q.available == q.supported + q.missed).all())
        self.assertTrue(q[q.stage != "initial"].omitted.eq(0).all())
        if (PUBLIC / "observed").exists():
            self.check("observed", result)
