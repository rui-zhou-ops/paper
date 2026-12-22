"""Guard against changes in the export protocol without storing any participant data."""

import unittest

import pandas as pd

from replay_review import EXPORT, HERE, ROLES, check_export, replay, summarize
from review_followup import flags


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = pd.read_csv(HERE / "results/SORT30_top.csv.gz")
        d = pd.read_csv(HERE / "results/SORT30_d2_ledger.csv.gz")
        d["id"] = [f"V{i:04d}" for i in range(1, len(d) + 1)]
        lookup = {(r.seq, r.new): r.id for r in d.itertuples()}
        d["sequence"] = d.seq
        d["status"] = d.role.map(ROLES)
        d["anchor_id"] = [lookup.get((r.seq, r.anchor_new), "") for r in d.itertuples()]
        d["answer"] = ""
        d.loc[d.role == "anchor", "answer"] = d.audit.map(
            lambda a: "same" if a == "correct" else "uncertain"
        )
        d["view_ms"] = 0
        d["edits"] = 0
        d.old = d.old.fillna(-1)
        cls.sample = d[EXPORT]

    def test_reconstruct_simulation(self):
        x, enabled, base, extra = replay(
            self.sample.sample(frac=1, random_state=91), self.top
        )
        self.assertFalse(enabled)
        self.assertEqual(len(x), 3356)
        self.assertEqual(summarize(base)["auto"], 540)
        self.assertEqual(summarize(extra)["review"], 2692)
        d = self.sample.copy()
        d.loc[d.id.isin(x[x.extra_candidate].id), "status"] = "scene_suggested"
        self.assertTrue(replay(d, self.top)[1])

    def test_no_routing_from_audit(self):
        _, _, base, _ = replay(self.sample, self.top.assign(audit="unknown"))
        self.assertEqual(summarize(base)["unknown"], 540)

    def test_bad_export(self):
        for name, value in [
            ("status", "pending"),
            ("edits", -1),
            ("view_ms", 0.5),
            ("old", -10),
            ("id", "V0002"),
            ("new", 88888),
            ("answer", ""),
        ]:
            with self.subTest(name=name, value=value):
                d = self.sample.copy()
                d[name] = d[name].astype(object)
                d.loc[0, name] = value
                with self.assertRaises(ValueError):
                    check_export(d, self.top)
        with self.assertRaises(ValueError):
            check_export(self.sample.iloc[1:], self.top)

    def test_false_reference(self):
        d = self.sample.copy()
        d.loc[d.status == "suggested", "anchor_id"] = "V0000"
        with self.assertRaisesRegex(ValueError, "supporting anchor"):
            replay(d, self.top)

    def test_cannot_propagate_past_block(self):
        d = pd.DataFrame(
            {
                "id": list("abcdefgh"),
                "anchor_id": list("AAAAAABB"),
                "start": [1, 2, 3, 5, 6, 7, 2, 3],
                "anchor_start": [4] * 8,
                "identity": [1, 0.88, 0.95, 0.95, 1, 0.7, 1, 1],
                "observable": [1] * 8,
            }
        )
        s = flags(d, 0.95)
        self.assertEqual(list(s[s.direct].id), ["b", "f"])
        self.assertEqual(list(s[s.blocked].id), ["a", "b", "f"])
        self.assertFalse(flags(d, 0).blocked.any())
