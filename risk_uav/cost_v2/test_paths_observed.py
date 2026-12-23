"""Aggregate identities, colour diagnostics and optional real-record replay."""

import os
from pathlib import Path
import unittest

from paths_freeze import PUBLIC, pd, np
from paths_observed import run as replay, ANSWERS
from paths_colour import center_rgb, run as appearance

OUT = PUBLIC / "observed"


def table(k):
    return pd.read_csv(OUT / (k + ".csv"))


class Audit(unittest.TestCase):
    def test_timing(self):
        t = table("timing").set_index("arm")
        p = table("paired").set_index("scope")
        self.assertEqual(t.pages.sum(), 36)
        self.assertEqual(t.relations.sum(), 48)
        self.assertEqual(p.loc["all", "pairs"], 12)
        self.assertTrue(t.active_s.le(t.wall_s).all())
        for arm in t.index:
            self.assertEqual(t.loc[arm, "active_s"], p.loc["all", arm + "_s"])
        np.testing.assert_allclose(p.joint_s - p.split_s, p.total_delta_s)
        np.testing.assert_allclose(p.total_delta_s / p.pairs, p.mean_delta_s)
        self.assertTrue(p.exact_two_sided.between(0, 1).all())

    def test_reference(self):
        q = table("quality")
        self.assertTrue(q[list(ANSWERS)].sum(axis=1).eq(q.n).all())
        self.assertTrue((q.correct + q.errors).eq(q.resolved).all())
        self.assertTrue(q.resolved.le(q.clear).all())
        self.assertTrue(q[q.reference == "unclear"].correct.eq(0).all())
        self.assertTrue(q[q.reference == "all"].clear.eq(14).all())
        g = table("groups")
        self.assertTrue(g.dual_answers.eq(g.bridge + g.missing + g.overlap).all())
        self.assertTrue(
            g.bridge.eq(g.bridge_same + g.bridge_wrong + g.bridge_unclear).all()
        )

    def test_colour(self):
        np.testing.assert_equal(
            center_rgb(np.ones((9, 9, 3)), [-1, -1, 9, 9]), [1, 1, 1]
        )
        self.assertIsNone(center_rgb(np.ones((9, 9, 3)), [10, 10, 2, 2]))
        t = table("colour")
        self.assertTrue(t.n.eq(t.same + t.different + t.unverified).all())
        self.assertTrue(
            t["tail"].eq(t.tail_same + t.tail_different + t.tail_unverified).all()
        )
        r = table("rerank")
        self.assertTrue(
            r.colour_same.eq(r.base_same + r.same_gained - r.same_lost).all()
        )
        for m in ("colour", "base"):
            self.assertTrue(
                (r[m + "_same"] + r[m + "_different"] + r[m + "_unclear"]).eq(r.n).all()
            )

    @unittest.skipUnless(
        os.getenv("UAVDT_NODE15_TIME"), "Needs private exports and frames"
    )
    def test_real(self):
        root = Path(os.environ["UAVDT_NODE15_ROOT"])
        archive = Path(os.environ["UAVDT_NODE14_ZIP"])
        observed = replay(
            root,
            archive,
            Path(os.environ["UAVDT_NODE15_TIME"]),
            root / "observed/visual.csv",
        )
        for name, d in {**observed, **appearance(root, archive)}.items():
            pd.testing.assert_frame_equal(
                d, table(name), check_dtype=False, rtol=1e-8, atol=1e-8
            )
