"""Unit and aggregate tests for node 25J. No private inputs."""

import unittest
from unittest.mock import patch

import cv2
import numpy as np
import pandas as pd

from capacity import LIMIT, read
from motion25_audit import controls, shifts
from motion25_eval import PAIR, decisions, graph, price
from motion25_evidence import mask_for, motion, quality, registration
from motion25_fit import BATCH, CONTEXT, OLD, features, fit_heads, nested
from motion25_joint import DEST


class Evidence(unittest.TestCase):
    def test_shift(self):
        a = np.random.default_rng(5).integers(0, 256, (280, 440), dtype=np.uint8)
        b = cv2.warpAffine(a, np.float32([[1, 0, 4], [0, 1, -3]]), (440, 280))
        mask = mask_for(a, [[100, 100, 45, 66]])
        self.assertFalse(mask[110, 110])
        mat, ratio, err = registration(a, b, mask, mask)
        np.testing.assert_allclose(mat[:2, 2], [4, -3], atol=0.2)
        self.assertGreater(ratio, 0.9)
        self.assertLess(err, 0.3)

    def test_invalid_motion(self):
        im = np.zeros((60, 90), np.uint8)
        self.assertIsNone(registration(im, im, im, im)[0])
        mask = np.full_like(im, 255)
        self.assertIsNone(registration(im, im, mask, mask)[0])

    def test_both_directions(self):
        a = np.array([7, 5, 1])
        b = np.array([10, 11, 15])
        u = np.outer(a, [3, 4])
        v = np.outer(b, [3, 4])
        self.assertEqual(motion(a, b, u, v, 5)["worst"], 0)
        z = motion(a, b, u, v + np.array([6, 8]), 5)
        self.assertEqual((z["forward"], z["reverse"], z["middle"]), (2, 2, 2))
        with self.assertRaisesRegex(ValueError, "Order"):
            motion(b, a, v, u, 1)

    def test_quality(self):
        q = quality(
            [[c, 0, 1, 0, 100, 1] for c in (0.9, 0.3, 0.4, 0.6)],
            np.ones((4, 4)),
            np.array([1, 2, 3, 8]),
        )
        self.assertEqual(q["third"], 0.4)
        self.assertEqual(q["density"], 0.5)

    def test_arms(self):
        cols = [
            "C_ok",
            "R_count",
            "T_worst",
            "CT_gain",
            "audit",
            "strict_ok",
            "seq",
            "target",
        ]
        self.assertEqual(features(cols, "base"), OLD)
        self.assertEqual(
            set(features(cols, "CT")) - set(OLD), {"C_ok", "T_worst", "CT_gain"}
        )
        self.assertNotIn("CT_gain", features(cols, "T"))
        self.assertEqual(len(features(cols, "CRT")), len(OLD) + 4)

    def test_fold_paths(self):
        # Trace only training memberships. No classifier or human response simulation.
        cols = list(dict.fromkeys([*CONTEXT, *OLD, "direct", "strict_ok"]))
        v = pd.DataFrame(0, index=BATCH, columns=cols).assign(node=BATCH, seq=BATCH)
        seen = []

        def tracer(train, test, cols, include_direct):
            self.assertEqual(set(test), {"seq", *OLD})
            self.assertFalse(set(train.seq) & set(test.seq))
            seen.append(tuple(train.seq))
            return pd.DataFrame(
                {"product": 0.0, "fit": [tuple(train.seq)] * len(test)},
                index=test.index,
            )

        def check(train, targets, test, kind):
            i = test.index[0]
            for j, ids in train.fit.items():
                self.assertEqual(set(ids), set(BATCH) - {i, j})
            self.assertEqual(set(test.fit.iloc[0]), set(BATCH) - {i})
            self.assertEqual(set(targets.index), set(BATCH) - {i})
            return 0.0

        with (
            patch("motion25_fit.fit_heads", tracer),
            patch("motion25_fit.calibration", check),
        ):
            self.assertEqual(len(nested(v, "base")), 4)
        self.assertEqual(len(set(seen)), 10)
        with self.assertRaisesRegex(ValueError, "leak"):
            fit_heads(v, v, OLD, False)


class Decision(unittest.TestCase):
    def setUp(self):
        self.spans = pd.DataFrame(
            {
                "seq": "s",
                "track": [1, 2, 3, 4],
                "first": [1, 5, 9, 13],
                "last": [3, 7, 11, 15],
                "length": 3,
            }
        )
        self.d = pd.DataFrame(
            [
                ["s", 5, 2, 1, 0.95],
                ["s", 9, 3, 2, 0.86],
                ["s", 9, 3, 1, 0.99],
                ["s", 13, 4, 3, 0.56],
            ],
            columns=PAIR + ["p"],
        )

    def test_bridge(self):
        self.assertEqual(set(graph(self.d, self.spans).index), {0, 1, 3})
        with self.assertRaises(ValueError):
            graph(self.d.assign(audit="unknown"), self.spans)

    def test_prediction_cap(self):
        z = decisions(self.d, self.spans, "p", {"equal": {"s": 3}})
        self.assertEqual(list(z.index[z.pick]), [0, 1])
        self.assertEqual(z.equal.sum(), 3)
        self.assertEqual(price(0.9), LIMIT)
        self.assertFalse(
            decisions(self.d.assign(p=0.89), self.spans, "p", {}).pick.any()
        )

    def test_archive(self):
        self.assertEqual(len(controls()), 24)
        g = read(DEST / "summary.csv")
        self.assertEqual(len(g), 115)
        self.assertFalse(any(r["passes"] == "True" for r in g))
        self.assertEqual(
            sum(
                10 * int(r["failed"]) <= int(r["auto"]) for r in g if r["node"] == "all"
            ),
            4,
        )

    def test_quota(self):
        values = shifts(read(DEST / "quota/curves.csv"))["redistribution"]
        self.assertEqual([r["forced_at_fixed"] for r in values], [27, 8, 16, 2, 1])
        self.assertEqual([r["min_dropped"] for r in values], [1, 0, 13, 0, 0])


if __name__ == "__main__":
    unittest.main()
