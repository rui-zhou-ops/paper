"""Protocol and statistical checks. No real participant data are used."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

from blind_audit import ALPHA, COLUMNS, LOOKS, N, action, draw, score, upper_count
from endpoint_gate import RESULTS, attach, choose, evaluate, load
from endpoint_model import supported, train
from review_followup import catalog


class Endpoints(unittest.TestCase):
    def test_labels_are_local_and_consistent(self):
        track = np.array([[i, 1] for i in range(1, 11)])
        lookup = {(i, 1): 7 for i in (1, 2, 3, 7, 8)}
        self.assertEqual(supported(track, True, lookup), 1)
        self.assertEqual(supported(track, False, lookup), 0)
        lookup[4, 1] = 6
        self.assertEqual(supported(track, True, lookup), 0)

    def test_holdout_not_in_training(self):
        table = pd.DataFrame(
            [
                {"seq": s, "tid": i, "frame": i, "head": i % 2, "label": i % 2}
                for s in ("M0203", "M0403", "M0601", "M0701", "M1302")
                for i in range(4)
            ]
        )
        calls = []

        def spy(x, y, fit, test):
            self.assertFalse((fit & test).any())
            self.assertFalse(set(table.seq[fit]) & set(table.seq[test]))
            self.assertEqual(x.shape[1], 1)
            calls.append(1)
            return np.repeat(0.5, test.sum())

        with patch("endpoint_model.probability", side_effect=spy):
            train(table)
        self.assertEqual(len(calls), 5)

    def test_no_audit_routing_or_hidden_coverage(self):
        d, top = load(None)
        scores = pd.read_csv(RESULTS / "endpoint_scores.csv")
        with self.assertRaises(ValueError):
            attach(d, top, scores)
        features = attach(d.drop(columns=["audit", "decision"]), top, scores)
        core, extra = choose(features, "plus_singletons", 0.9)
        self.assertTrue(core.isdisjoint(extra))
        self.assertEqual((len(core), len(extra)), (21, 19))
        metrics = evaluate(d, core | extra)
        self.assertEqual(metrics["auto"] + metrics["review"], 3356)
        self.assertEqual(metrics["correct"], 34)
        self.assertFalse(evaluate(d, set())["meets_both"])


class Audit(unittest.TestCase):
    def test_two_looks(self):
        self.assertEqual(action(36, 0)["upper_count"], 62)
        self.assertEqual(action(36, 1)["action"], "continue")
        self.assertEqual(action(36, 2)["action"], "continue")
        self.assertEqual(action(36, 3)["action"], "stop_inconclusive")
        self.assertEqual(action(73, 2)["upper_count"], 58)
        self.assertEqual(action(73, 3)["action"], "stop_inconclusive")
        with self.assertRaises(ValueError):
            action(39, 0)

    def test_exact_coverage_all_counts(self):
        # For each possible total K, simultaneous noncoverage is at most
        # the sum of the two marginal noncoverage probabilities.
        k = np.arange(N + 1)
        total = np.zeros(N + 1)
        for n in LOOKS:
            x = np.arange(n + 1)
            u = np.array([upper_count(N, n, int(b)) + b for b in x])
            mass = hypergeom.pmf(x[:, None], N, k[None, :], n)
            prob = (mass * (u[:, None] < k[None, :])).sum(axis=0)
            self.assertLessEqual(prob.max(), ALPHA + 1e-12)
            total += prob
        self.assertLessEqual(total.max(), 0.05 + 1e-12)

    def test_frozen_draw_and_invalid_continuation(self):
        cases = catalog()
        with (
            tempfile.TemporaryDirectory() as td,
            patch("blind_audit.population", return_value=sorted(cases)[:N]),
        ):
            folder = Path(td)
            ids = draw(folder)
            self.assertEqual(draw(folder), ids)
            self.assertEqual(len(set(ids)), 73)
            first = folder / "first.csv"
            second = folder / "second.csv"

            def submit(path, batch, answers):
                rows = [
                    [
                        i,
                        *[cases[i][k] for k in ["seq", "old", "new", "start"]],
                        a,
                        10,
                        0,
                    ]
                    for i, a in zip(batch, answers, strict=True)
                ]
                pd.DataFrame(rows, columns=COLUMNS).to_csv(path, index=False)

            submit(first, ids[:36], ["same"] * 36)
            submit(second, ids[36:], ["same"] * 36 + ["uncertain"])
            with self.assertRaises(ValueError):
                score(folder, first, second)
            submit(first, ids[:36], ["same"] * 35 + ["different"])
            self.assertEqual(score(folder, first, second)["upper_count"], 58)
            submit(second, ids[36:40], ["same"] * 4)
            with self.assertRaises(ValueError):
                score(folder, first, second)
