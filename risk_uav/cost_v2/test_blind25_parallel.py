"""Denominators and recomputation for 25B. No response fixtures or simulated ratings."""

from collections import Counter
from pathlib import Path
import csv
import json
import os
import unittest

from blind25 import LETTERS, PUBLIC
from blind25_intake import intake
from blind25_parallel import check_roles, run, PAIR, REPEAT, EXPECTED
from blind25_report import COUNTS, SECTIONS, report

LOCAL = os.environ.get("NODE25B_RETURNS")


class RolesAndDesign(unittest.TestCase):
    def test_public_counts(self):
        def rows(name):
            with (PUBLIC / name).open(encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))

        counts = rows("aggregate.csv")
        paired = rows("paired.csv")
        self.assertEqual(len(counts), 12)
        self.assertEqual(tuple(p["subset"] for p in paired), SECTIONS)
        for p, expected in zip(
            paired,
            ((36, 35, 92), (13, 12, 32), (23, 23, 60), (31, 31, 80)),
            strict=True,
        ):
            groups, picks, candidates = expected
            by_role = {r["role"]: r for r in counts if r["subset"] == p["subset"]}
            self.assertEqual(set(by_role), {"independent_A", "independent_B", "repeat"})

            def total(row, *keys):
                return sum(int(row[k]) for k in keys)

            for r in by_role.values():
                self.assertEqual(
                    tuple(int(r[k]) for k in ("groups", "old_picks", "candidates")),
                    expected,
                )
                self.assertEqual(total(r, *COUNTS), picks)
                self.assertEqual(
                    total(r, "old_same", "old_different", "old_other_or_unassessed"),
                    picks,
                )
                self.assertEqual(
                    total(
                        r,
                        "old_middle_named",
                        "old_middle_absent",
                        "old_middle_uncertain",
                    ),
                    int(r["old_same"]),
                )
                self.assertEqual(
                    total(r, "binary_agree", "binary_disagree", "not_binary"),
                    candidates,
                )
            self.assertEqual(total(p, "both_old", "one_old", "neither_old"), picks)
            self.assertEqual(
                total(
                    p, "both_same_vehicle", "both_different_vehicle", "other_identity"
                ),
                picks,
            )
            self.assertEqual(
                total(
                    p,
                    "same_direct",
                    "both_none",
                    "both_uncertain",
                    "same_target_stop",
                    "split",
                ),
                groups,
            )
            self.assertEqual(
                total(p, "split_one_direct", "split_two_direct", "split_no_direct"),
                int(p["split"]),
            )
            self.assertEqual(
                total(p, "binary_agree", "binary_disagree", "not_binary"), candidates
            )
            self.assertEqual(
                2 * int(p["both_old"]) + int(p["one_old"]),
                sum(
                    int(by_role[role]["same_pick"])
                    for role in ("independent_A", "independent_B")
                ),
            )

    def test_scope(self):
        lock = json.loads((PUBLIC / "lock.json").read_bytes())
        self.assertEqual(
            (
                lock["priority"],
                lock["coverage"],
                lock["original_picks"],
                lock["unresolved_picks"],
                lock["options"],
            ),
            (13, 23, 35, 31, 92),
        )
        self.assertEqual(PAIR, ("R1", "R2"))
        self.assertEqual(REPEAT, "R3")
        self.assertNotIn(REPEAT, PAIR)

    def test_refuse_mixed_roles(self):
        for invalid in (
            dict.fromkeys(EXPECTED, "independent"),
            dict(R1="repeat", R2="independent", R3="independent"),
            dict(R1="independent", R2="independent"),
        ):
            with self.assertRaises(ValueError):
                check_roles({"roles": invalid})
        with self.assertRaises(ValueError):
            check_roles({"roles": EXPECTED, "deviations_recorded": False})


@unittest.skipUnless(
    LOCAL, "Requires authorized, sealed local returns and previous comparison"
)
class LocalCrossCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pack = Path(LOCAL)
        run(pack, True)
        cls.out = pack / "admin/intake-01-comparison"
        _, cls.keys, cls.answers = intake(pack)
        cls.stats = json.loads((cls.out / "summary.json").read_bytes())

    def test_raw_decisions(self):
        self.assertEqual(set(self.stats["independent"]), {"R1", "R2"})
        for r in ("R1", "R2", "R3"):
            counts = self.stats["repeat"] if r == "R3" else self.stats["independent"][r]
            for part, keep in {
                "all": lambda k: True,
                "coverage": lambda k: k["reason"] == "coverage",
                "priority": lambda k: k["reason"] != "coverage",
                "lacked_strict": lambda k: k["unknown"],
            }.items():
                subset = [
                    (k, a)
                    for k, a in zip(self.keys, self.answers[r], strict=True)
                    if keep(k) and k["chosen"]
                ]
                observed = Counter()
                for k, a in subset:
                    x = a["decision"]
                    if x == k["chosen"]:
                        observed["same_pick"] += 1
                    elif x in tuple(LETTERS):
                        observed["another_pick"] += 1
                    else:
                        observed[x or "target_" + a["target"]] += 1
                self.assertEqual(dict(observed), counts[part]["decisions"])
                self.assertEqual(len(subset), counts[part]["picks"])

    def test_local_report_matches_public(self):
        report(Path(LOCAL), True, True)

    def test_independent_pairs_only(self):
        a, b = self.answers["R1"], self.answers["R2"]
        pairs = self.stats["paired_descriptive"]["all"]
        picks = [
            {
                i
                for i, k in enumerate(self.keys)
                if k["chosen"] and answers[i]["decision"] == k["chosen"]
            }
            for answers in (a, b)
        ]
        common = len(picks[0] & picks[1])
        one = len(picks[0] ^ picks[1])
        neither = 35 - len(picks[0] | picks[1])
        self.assertEqual(
            [pairs["support_histogram"].get(str(i), 0) for i in range(3)],
            [neither, one, common],
        )
        split = sum(
            (x["decision"] or x["target"]) != (y["decision"] or y["target"])
            for x, y in zip(a, b, strict=True)
        )
        self.assertEqual(split, pairs["decisions"].get("split", 0))
        matrix = Counter()
        for x, y in zip(a, b, strict=True):
            for u, v in zip(x["labels"], y["labels"], strict=True):
                classes = [(label or "").removesuffix("_shift") for label in (u, v)]
                if set(classes) <= {"same", "different"}:
                    matrix["agree" if classes[0] == classes[1] else "disagree"] += 1
                else:
                    matrix["not_binary"] += 1
        self.assertEqual(sum(matrix.values()), 92)
        self.assertEqual(dict(matrix), pairs["candidate_identity"])

    def test_separate_referrals(self):
        detail = json.loads((self.out / "detail.json").read_bytes())
        ordered = json.loads((self.out / "referrals.json").read_bytes())
        expected = sorted(
            {i for r in ("R1", "R2") for i, d in enumerate(detail[r], 1) if d["flags"]}
        )
        self.assertEqual([r["index"] for r in ordered], expected)
        self.assertTrue(all(set(r["flags"]) == {"R1", "R2"} for r in ordered))
        repeat = json.loads((self.out / "repeat_referrals.json").read_bytes())
        self.assertEqual(
            repeat, [i for i, d in enumerate(detail["R3"], 1) if d["flags"]]
        )
        self.assertEqual(self.stats["independent_referrals"], len(expected))
        self.assertEqual(self.stats["repeat_referrals"], len(repeat))


if __name__ == "__main__":
    unittest.main()
