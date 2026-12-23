"""Public cohort checks. Full replay runs only with an explicit private input."""

from io import StringIO
import os
import unittest

import neighbor_value as nv
from neighbor_value import HERE, np, pd
from scipy.optimize import minimize
from scipy.special import expit

RESULTS = HERE / "results"


class NeighborStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = pd.read_csv(RESULTS / "SORT30_top.csv.gz")
        cls.groups = nv.build(cls.top.drop(columns="audit"), 2, 0.25)
        cls.edges = nv.load_edges(cls.top)
        cls.table = pd.read_csv(RESULTS / "neighbor_value.csv").set_index("analysis")
        cls.detail = pd.read_csv(RESULTS / "neighbor_strata.csv")

    def test_public_population_independent_of_replies(self):
        # Derive the cohort directly from the frozen chains, without any replies.
        chains = [s for s in self.groups if len(s) > 1]
        self.assertEqual(len(chains), 382)
        for steps, name in enumerate(["primary", "two_steps", "three_steps"], 1):
            keys = []
            for segment in chains:
                i = np.argmin([r.score for r in segment])
                for k in (i - steps, i + steps):
                    if 0 <= k < len(segment):
                        keys.append((segment[k].seq, segment[k].new))
            self.assertEqual(len(set(keys)), len(keys))
            ref = self.edges.loc[keys]
            row = self.table.loc[name]
            self.assertEqual(len(ref), row.pairs)
            for tag in ("correct", "wrong", "unknown", "returns"):
                self.assertEqual(ref.audit.eq(tag).sum(), row[tag])
            if steps == 1:
                loss = np.mean((ref.score - ref.audit.eq("correct")) ** 2)
                self.assertAlmostEqual(
                    loss, self.table.loc["frozen_scores", "brier_product"], 9
                )

    def test_no_private_input_no_path(self):
        with self.assertRaisesRegex(ValueError, "pivot"):
            nv.opportunities(self.groups, {})
        with self.assertRaisesRegex(ValueError, "headers"):
            nv.verified_replies(RESULTS / "neighbor_value.csv", self.top)

    def test_feature_and_fold_isolation(self):
        own, full = nv.feature_sets(False)
        self.assertTrue(set(own) < set(full))
        self.assertFalse(
            any(
                s in c
                for s in ("audit", "status", "answer", "score", "view_ms", "edits")
                for c in full
            )
        )
        d = self.edges.reset_index().iloc[::9].copy()
        d["prefix"] = d.seq.str[:3]
        d["fold"] = d.prefix.map(nv.FOLD)
        y = d.audit.eq("correct").to_numpy(float)
        hold = d.fold.eq(1).to_numpy()
        self.assertTrue(hold.any())
        weight = np.ones(len(d))
        pred, _ = nv.predict(d, y, nv.RAW, None, weight)
        y[hold] = 1 - y[hold]
        modified, _ = nv.predict(d, y, nv.RAW, None, weight)
        np.testing.assert_array_equal(pred[hold], modified[hold])
        d.iloc[0, d.columns.get_loc("fold")] = -1
        with self.assertRaisesRegex(ValueError, "prefix"):
            nv.predict(d, y, nv.RAW, None, weight)

    def test_public_consistency(self):
        self.assertFalse(
            {"seq", "anchor", "id", "old", "new", "view_ms", "answer", "edits"}
            & (set(self.table) | set(self.detail))
        )
        for _, row in self.table.iterrows():
            self.assertEqual(
                row.pairs, row.correct + row.wrong + row.unknown + row.returns
            )
            for metric in ("brier", "log"):
                self.assertAlmostEqual(
                    row[metric + "_B"] - row[metric + "_C"], row[metric + "_gain"], 8
                )
        t = self.table.loc["primary"]
        self.assertEqual(t.pairs, t.targets)
        self.assertEqual(
            t.pairs - t.unknown - t.returns,
            self.table.loc["conditional_identity", "pairs"],
        )
        self.assertEqual(self.table.loc["active_path", "queries"], 400)
        for _, sub in self.detail.groupby(self.detail.stratum.str.startswith("fold_")):
            for c in ("queries", "pairs", "correct", "wrong", "unknown", "returns"):
                self.assertEqual(sub[c].sum(), t[c])
            for metric in ("brier_gain", "log_gain", "brier_A", "brier_B", "brier_C"):
                self.assertAlmostEqual(
                    np.average(sub[metric], weights=sub.pairs), t[metric], 8
                )

    @unittest.skipUnless(
        os.environ.get("UAVDT_NODE11_REVIEW"), "Private export not provided"
    )
    def test_original_review(self):
        tables = nv.analyze(os.environ["UAVDT_NODE11_REVIEW"])
        for table, name in zip(tables, ["value", "strata", "posthoc"], strict=True):
            public = pd.read_csv(RESULTS / f"neighbor_{name}.csv")
            data = pd.read_csv(StringIO(table.to_csv(index=False)))
            pd.testing.assert_frame_equal(
                data, public, check_dtype=False, atol=1e-7, rtol=1e-6
            )

    @unittest.skipUnless(
        os.environ.get("UAVDT_NODE11_REVIEW"), "Private export not provided"
    )
    def test_primary_by_shared_track_and_direct_likelihood(self):
        # Rebuild immediate pairs by shared ID, then solve the penalized likelihood
        # directly with SciPy. No opportunities(), attach(), or sklearn estimators.
        form = pd.read_csv(os.environ["UAVDT_NODE11_REVIEW"]).set_index(
            ["sequence", "new"]
        )
        fields = nv.RAW + nv.CONTEXT
        x, y, folds = [], [], []
        for chain in self.groups:
            if len(chain) < 2:
                continue
            pivot = min(chain, key=lambda r: r.score)
            key = (pivot.seq, pivot.new)
            self.assertEqual(form.loc[key, "status"], "queried")
            reply = form.loc[key, "answer"]
            for r in chain:
                if r.old != pivot.new and r.new != pivot.old:
                    continue
                target = self.edges.loc[(r.seq, r.new)]
                x.append(
                    [
                        *target[fields],
                        *self.edges.loc[key, fields],
                        r.start > pivot.start,
                        len(chain),
                        abs(r.start - pivot.start),
                        reply == "different",
                        reply == "uncertain",
                    ]
                )
                y.append(target.audit == "correct")
                folds.append(nv.FOLD[r.seq[:3]])
        x, y, folds = np.asarray(x, float), np.asarray(y, float), np.asarray(folds)
        self.assertEqual(len(y), 439)
        for arm, width in (("A", 9), ("B", 21), ("C", 23)):
            p = np.zeros(len(y))
            for k in range(5):
                train = folds != k
                z = x[:, :-2]
                scale = z[train].std(axis=0)
                scale[scale == 0] = 1
                z = (z - z[train].mean(axis=0)) / scale
                design = np.column_stack([np.ones(len(y)), z, x[:, -2:]])[
                    :, : width + 1
                ]
                Z, Y = design[train], y[train]

                def objective(w):
                    a = Z @ w
                    penalty = w.copy()
                    penalty[0] = 0
                    loss = np.sum(np.logaddexp(a, 0) - Y * a) + 0.5 * (
                        penalty @ penalty
                    )
                    return loss, Z.T @ (expit(a) - Y) + penalty

                fit = minimize(
                    objective, np.zeros(width + 1), method="BFGS", jac=True, tol=1e-8
                )
                self.assertLess(np.max(np.abs(fit.jac)), 2e-5)
                p[~train] = expit(design[~train] @ fit.x)
            self.assertAlmostEqual(
                np.mean((p - y) ** 2),
                self.table.loc["primary", "brier_" + arm],
                delta=1e-7,
            )


if __name__ == "__main__":
    unittest.main()
