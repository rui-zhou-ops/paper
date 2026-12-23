"""Public consistency and optional replay tests for both node 16 supplements."""

import os
from pathlib import Path
from unittest import TestCase, skipUnless
import attributes_observed
import road_diagnosis
import road_eval
import road_rules
from road_register import roster
from road_rules import apply, cross, segment, pd, np
from attributes_freeze import PUBLIC


def table(key):
    return pd.read_csv(PUBLIC / (key + ".csv"))


class RoadTests(TestCase):
    def test_segment(self):
        line = (0, 0, 10, 0, 5)
        self.assertEqual(cross((3, 3), (3, -4), 10, [line]), (True, True))
        self.assertEqual(cross((3, 1), (3, -4), 10, [line]), (True, False))
        self.assertIsNone(segment((3, 3), (11, -4), line))
        self.assertIsNone(segment((3, 3), (7, 6), line))
        self.assertFalse(any(apply("M0702", None, (0, 0))))
        self.assertTrue(
            road_diagnosis.interior(
                (np.array([3, 2]), np.array([3, -2]), 8, False),
                [line, (0, 4, 10, 4, 8)],
            )
        )

    def test_observed(self):
        v = table("observed/validation")
        self.assertEqual(v.n.sum(), 24)
        self.assertTrue((v.vehicle + v.other + v.uncertain == v.n).all())
        self.assertEqual(v.population.sum(), 810)
        self.assertEqual(v.other.sum(), 2)
        t = table("observed/time_cost").set_index("group")
        for col in ["n", "active_s", "wall_s", "pauses", "other"]:
            self.assertAlmostEqual(
                t.loc["total", col], t.loc["weak", col] + t.loc["pass", col]
            )
        self.assertEqual(t.loc["total", "touched_pairs"], 5)

    def test_cohort(self):
        cov = table("road/coverage")
        self.assertEqual(set(cov.seq), set(roster().seq))
        self.assertTrue((cov.mapped <= cov.edges).all())
        self.assertTrue((cov.any_road <= cov.mapped).all())
        self.assertEqual(cov.events.sum(), 3546)
        self.assertEqual(cov.edges.sum(), 11471)
        self.assertTrue(
            (cov.edges == cov.correct + cov.wrong + cov.unknown + cov.returns).all()
        )
        r = table("road/ranking")
        self.assertTrue(
            (r.events == r.correct + r.wrong + r.unknown + r.returns + r["empty"]).all()
        )
        a = table("road/automatic")
        self.assertTrue((a.manual + a.auto == a.events).all())
        np.testing.assert_allclose(a.strict, 1 - a.correct / a.auto.replace(0, np.nan))
        self.assertEqual(a.returned.sum(), 0)

    def test_diagnostics(self):
        v = table("road/screen")
        self.assertTrue(
            (
                v.conflict
                == v.held_correct + v.held_wrong + v.held_unknown + v.held_returns
            ).all()
        )
        self.assertTrue((v.extra_saved + v.newly_empty == v.conflict).all())
        p = v[v.group == "node16_fusion"].set_index("rule")
        self.assertEqual(
            p.loc["union", "held_wrong"],
            p.loc["appearance", "held_wrong"] + p.loc["incremental", "held_wrong"],
        )
        d = table("road/posthoc_budget")
        by = d.groupby(["group", "base", "gate"])
        for _, g in by:
            z = g.set_index("mode")
            for k in ["held", "affected"]:
                self.assertEqual(z.loc["map", k], z.loc["low", k])
            for k in ["held", "correct", "wrong", "unknown"]:
                self.assertEqual(
                    z.loc["map", k] - z.loc["low", k],
                    z.loc["map_only", k] - z.loc["low_only", k],
                )
        h = table("road/posthoc_parking")
        self.assertTrue((h.n == h.unknown).all())
        self.assertTrue(
            (
                h.n == h.coexisting + h.same_track + h.different_track + h.unresolved
            ).all()
        )


@skipUnless(
    os.getenv("UAVDT_ROAD_ROOT") and os.getenv("UAVDT_NODE14_ZIP"),
    "Private camera caches and inputs required",
)
class LocalRoadTests(TestCase):
    def test_replay(self):
        q = Path(os.environ["UAVDT_ROAD_ROOT"])
        root = q.parent.parent
        archive = Path(os.environ["UAVDT_NODE14_ZIP"])
        scores = pd.read_csv(q / "scores.csv", float_precision="round_trip")
        v, c = road_rules.signals(root, q / "camera", scores)
        for key, d in [("roads", v), ("coverage", c)]:
            pd.testing.assert_frame_equal(
                d,
                pd.read_csv(
                    q / "choices" / (key + ".csv"), float_precision="round_trip"
                ),
            )
        out = road_eval.run(root, archive, q / "choices")
        out.update(road_diagnosis.run(root, archive, q / "choices", q / "camera"))
        for key, d in out.items():
            with self.subTest(key=key):
                pd.testing.assert_frame_equal(
                    d.reset_index(drop=True),
                    table("road/" + key),
                    check_dtype=False,
                    rtol=1e-8,
                    atol=1e-8,
                )

    @skipUnless(os.getenv("UAVDT_NODE16_ANSWERS"), "Private node 16 answers required")
    def test_blind(self):
        root = Path(os.environ["UAVDT_ROAD_ROOT"]).parent
        a = Path(os.environ["UAVDT_NODE16_ANSWERS"])
        out = attributes_observed.observed(root, a, root / "node16-validity.html")
        for key, d in out.items():
            pd.testing.assert_frame_equal(
                d.reset_index(drop=True),
                table("observed/" + key),
                check_dtype=False,
                rtol=1e-8,
                atol=1e-8,
            )
