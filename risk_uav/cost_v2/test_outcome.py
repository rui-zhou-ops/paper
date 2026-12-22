"""Tests use synthetic routes and non-identifying published totals."""

import json
import unittest
from fractions import Fraction
from math import comb

import pandas as pd

from audit_outcome import HERE, partition
from blind_audit import action


class RecordedAudit(unittest.TestCase):
    def test_never_release_intermediate_or_failed_attempts(self):
        events = pd.DataFrame(
            {"id": range(660), "status": ["suggested"] * 659 + ["queried"]}
        )
        original = events.copy()
        with self.assertRaisesRegex(ValueError, "second look"):
            partition(events, range(657), range(36), action(36, 1))
        for n, x, retained in [(36, 0, 621), (36, 4, 0), (73, 2, 584), (73, 3, 0)]:
            z = partition(events, range(657), range(n), action(n, x))
            self.assertEqual(z.route.eq("retained").sum(), retained)
            self.assertEqual(z.route.eq("inspected").sum(), n)
            self.assertEqual(z.route.eq("targeted").sum(), 2)
            self.assertEqual(z.route.eq("fallback").sum(), 657 - n - retained)
        pd.testing.assert_frame_equal(events, original)
        with self.assertRaises(ValueError):
            partition(events, range(657), range(36, 73), action(36, 0))

    def test_exact_zero_failure_limit(self):
        observed = json.loads((HERE / "results/audit_observed.json").read_text())
        d = observed["decision"]
        self.assertEqual(d, action(36, 0))
        u = d["upper_count"]
        self.assertGreater(Fraction(comb(657 - u, 36), comb(657, 36)), Fraction(1, 40))
        self.assertLessEqual(
            Fraction(comb(657 - u - 1, 36), comb(657, 36)), Fraction(1, 40)
        )
        self.assertLessEqual(d["upper_rate"], 0.10)
        self.assertGreater(observed["retained"]["strict_unconfirmed_fraction"], 0.10)
        for key in ["n", "correct", "wrong", "returns", "unknown"]:
            self.assertEqual(
                observed["pool"][key],
                observed["sample"][key] + observed["retained"][key],
            )
        self.assertEqual(sum(observed["counts"].values()), 3356)
        self.assertEqual(observed["manual"] + observed["retained"]["n"], 3356)
        self.assertEqual(
            observed["baseline"] - observed["manual"], observed["net_saved"]
        )
