import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from chains import Edge, build, per_event, plan, simulate, summarize
from context import extract, signals
from local_gate import extend

ROOT = Path(__file__).resolve().parent


def chain(scores):
    return [Edge("M0203", k + 2, k + 1, 10 * (k + 1), s) for k, s in enumerate(scores)]


class TestReview(unittest.TestCase):
    def test_one_choice_per_old_id(self):
        top = pd.DataFrame([Edge("x", 2, 1, 4, 0.5), Edge("x", 3, 1, 6, 0.9)]).assign(
            delay=2
        )
        self.assertEqual(build(top, 2, 0.25)[0][0].new, 3)

    def test_cutoff_and_radius(self):
        g = chain([0.55, 0.72, 0.3, 0.46, 0.39, 0.5])
        actions = plan(g, lambda e: True, radius=1)
        self.assertEqual(actions[0][0], g[2])
        self.assertEqual(
            {e for e, role, _ in actions if role == "auto"}, {g[1], g[3], g[5]}
        )
        self.assertEqual(len({e for e, _, _ in actions}), len(g))

    def test_negative_splits_both_sides(self):
        g = chain([0.53, 0.69, 0.3, 0.72, 0.64])
        actions = plan(g, lambda e: e != g[2])
        self.assertEqual(
            [e for e, r, _ in actions if r == "anchor"], [g[2], g[0], g[-1]]
        )
        self.assertEqual(
            [ref for e, r, ref in actions if r == "auto"], [g[0].new, g[-1].new]
        )
        self.assertFalse(any(r == "auto" for _, r, _ in plan(g, lambda e: False)))

    def test_no_peek_at_unqueried_labels(self):
        g = chain([0.5, 0.29, 0.78])

        class Restricted(dict):
            def __getitem__(self, key):
                if key != (g[1].seq, g[1].new):
                    raise AssertionError("unpaid lookup")
                return "correct"

        out = simulate([g], Restricted(), lambda k, t: t == "correct", "weak", 0.4, 3)
        self.assertEqual(sum(r[4] == "auto" for r in out), 2)

    def test_video_gate_never_borrows_votes(self):
        singleton = Edge("a", 20, 14, 45, 0.75)
        rows = [("a", 20, 14, 0, "individual", None)]
        votes = {("b", n): True for n in range(40)}
        votes.update({("a", n): n < 7 for n in range(9)})
        self.assertEqual(extend(rows, [[singleton]], votes), rows)
        votes["a", 9] = False
        self.assertEqual(extend(rows, [[singleton]], votes)[0][4], "auto")
        votes["a", 0] = False
        self.assertEqual(extend(rows, [[singleton]], votes), rows)

    def test_absent_candidate_costs_one(self):
        raw = pd.DataFrame(
            [
                {
                    "seq": "s",
                    "new": 2,
                    "old": 1,
                    "start": 10,
                    "delay": 0,
                    "score": 0.5,
                    "audit": "wrong",
                }
            ]
        )
        result = summarize(per_event(raw, 2, []))
        self.assertEqual(result["review"], 1)
        self.assertTrue(np.isnan(result["upper"]))

    def test_evidence_is_prefix_invariant(self):
        x = {
            i: np.array([[i, 1 if i <= 5 else 2, 35.0, 40.0, 10.0, 24.0, 1.0]])
            for i in range(1, 12)
        }
        ref = {t: q.copy() for t, q in x.items()}
        keys = pd.DataFrame([{"old": 1, "new": 2, "start": 6, "delay": 2}])
        a = extract(keys, signals(x, ref, ref))
        for i in range(9, 12):
            x[i][:, 2] = 12
            ref[i][:, 1] = 5
        b = extract(keys, signals(x, ref, ref))
        pd.testing.assert_frame_equal(a, b)

    def test_replay_matches_archived_rows(self):
        top = pd.read_csv(ROOT / "results/SORT30_top.csv.gz")
        truth = {(r.seq, r.new): r.audit for r in top[top.delay == 2].itertuples()}
        groups = build(top.drop(columns=["audit"]), 2, 0.25)
        answers = {}

        def manual(key, label):
            answers[key] = label == "correct"
            return answers[key]

        log = simulate(groups, truth, manual, "weak", 0.40, 3)
        for tag, rows in [("ledger", log), ("extended", extend(log, groups, answers))]:
            events = per_event(top, 2, rows)
            reference = pd.read_csv(ROOT / f"results/SORT30_d2_{tag}.csv.gz")
            self.assertEqual(len(events), 3356)
            self.assertEqual(events.role.tolist(), reference.role.tolist())
            self.assertEqual(len(answers), int(events.role.eq("anchor").sum()))
            self.assertFalse(
                events[events.role == "auto"].duplicated(["seq", "old"]).any()
            )
            self.assertEqual(summarize(events), summarize(reference))


if __name__ == "__main__":
    unittest.main()
