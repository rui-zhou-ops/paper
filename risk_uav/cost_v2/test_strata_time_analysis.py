"""Checks of group accounting and optional replay of the actual node 14 export."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from strata_time_analysis import (
    OUT,
    PUBLIC,
    ROLES,
    METHODS,
    COLUMNS,
    exact_p,
    read_trial,
    run,
    locked,
    np,
    pd,
)


def read(name):
    return pd.read_csv(OUT / (name + ".csv"))


class TimedReview(unittest.TestCase):
    def test_randomization_distribution(self):
        # Algebraic test of the sign distribution, unrelated to any pilot answers.
        self.assertEqual(exact_p(np.array([1, 2, 3])), 0.25)
        self.assertEqual(exact_p(np.array([3, -3])), 1.0)
        self.assertEqual(exact_p(np.array([2, 2, 0])), 0.5)

    def test_group_accounting(self):
        table = read("quality")
        self.assertEqual(len(table), 12)
        self.assertTrue((table.known + table.no_reference == table.n).all())
        self.assertTrue((table.correct + table.wrong == table.clear).all())
        self.assertTrue((table.uncertain + table.nonvehicle == table.unresolved).all())
        self.assertTrue((table.known_unresolved + table.clear == table.known).all())
        self.assertTrue(
            (
                table.unresolved + table.unverifiable_decisions + table.clear == table.n
            ).all()
        )
        self.assertTrue((table.expanded <= table.n).all())
        self.assertTrue((table.loc[table.arm == "full", "expanded"] == 0).all())
        self.assertTrue((table.active_s <= table.wall_s + 1e-6).all())
        np.testing.assert_allclose(table.first_s + table.after_choice_s, table.active_s)
        for arm in ("full", "staged", "both"):
            part = table[table.arm == arm].set_index("role")
            self.assertEqual(part.loc["all", "n"], 36 if arm == "both" else 18)
            fields = [
                "n",
                "active_s",
                "wall_s",
                "expanded",
                "clear",
                "unresolved",
                "correct",
                "wrong",
                "pauses",
            ]
            np.testing.assert_allclose(
                part.loc[list(ROLES), fields].sum().to_numpy(float),
                part.loc["all", fields].to_numpy(float),
            )
        pair = read("paired").set_index("role")
        self.assertEqual(pair.loc["all", "pairs"], 18)
        self.assertTrue((pair.exact_two_sided.between(0, 1)).all())
        np.testing.assert_allclose(
            pair.mean_delta_s, (pair.staged_s - pair.full_s) / pair.pairs
        )
        np.testing.assert_allclose(pair.saved_fraction, 1 - pair.staged_s / pair.full_s)

    def test_posthoc_coverage(self):
        x = read("posthoc_reference")
        self.assertTrue(
            (
                x.unique_reference_link + x.reference_no_link + x.reference_unclear
                == x.n
            ).all()
        )
        self.assertTrue((x.link_chosen + x.no_link + x.unresolved == x.n).all())
        self.assertTrue((x.link_no_clear_reference <= x.reference_unclear).all())
        delta = read("posthoc_order").set_index("subset")
        self.assertEqual(
            delta.loc["staged_first", "pairs"] + delta.loc["staged_second", "pairs"], 18
        )

    def test_locked_queue_projection(self):
        book = (
            pd.read_csv(PUBLIC / "priority.csv")
            .query("scenario=='primary'")
            .set_index("method")
        )
        q = read("quality")
        costs = read("projections")
        self.assertEqual(len(costs), 4 * len(METHODS))
        for scenario, b in costs.groupby("scenario"):
            b = b.set_index("method")
            a = scenario if scenario in ("full", "staged") else "both"
            prices = (
                q[q.arm == a]
                .set_index("role")
                .loc[list(ROLES), "median_s" if scenario == "median" else "mean_s"]
            )
            seconds = book.loc[b.index, COLUMNS].to_numpy() @ prices.to_numpy()
            np.testing.assert_allclose(seconds, b.projected_s)
            np.testing.assert_allclose(
                1 - b.projected_s / b.loc["low_score", "projected_s"],
                b.saved_vs_low_fraction,
                atol=1e-8,
            )
            self.assertEqual(b.loc["strata", "overlap"], 2)
            self.assertEqual(b.loc["low_score", "overlap"], 11)
            self.assertAlmostEqual(
                b.loc["strata", "saved_vs_low_s"],
                prices.C + 400 * prices.L - 201 * prices.H,
                places=4,
            )
        s = read("sensitivity")
        self.assertTrue((s.min_saving <= s.max_saving).all())
        self.assertTrue(s.video_deletions.eq(9).all())

    @unittest.skipUnless(
        all(
            os.getenv(k)
            for k in [
                "UAVDT_NODE14_TRACKS",
                "UAVDT_NODE14_ZIP",
                "UAVDT_NODE14_LOCKED",
                "UAVDT_NODE14_ANSWERS",
            ]
        ),
        "Original local pilot required",
    )
    def test_original_replay(self):
        f, tracks, z, ans = (
            Path(os.environ["UAVDT_NODE14_" + k])
            for k in ("LOCKED", "TRACKS", "ZIP", "ANSWERS")
        )
        for key, tab in run(f, tracks, z, ans).items():
            expected = tab.to_csv(
                index=False, lineterminator="\n", float_format="%.10g"
            ).encode()
            self.assertEqual((OUT / (key + ".csv")).read_bytes(), expected)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "incomplete.json"
            obj = json.loads(ans.read_text(encoding="utf-8-sig"))
            obj["rows"].pop()
            path.write_text(json.dumps(obj), encoding="utf-8")
            with self.assertRaises(ValueError):
                read_trial(path, locked(f)["pilot"])


if __name__ == "__main__":
    unittest.main()
