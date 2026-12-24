"""Node 25B design and input guards. No completed or simulated questionnaire."""

from collections import Counter
import json
import os
from pathlib import Path
import unittest

from blind25 import (
    PUBLIC,
    ORIGINAL,
    SCHEMA,
    TEMPLATE,
    LETTERS,
    read,
    encode,
    sha,
    middle_names,
)
from blind25_check import sealed, validate, display_check, decision_check

PACK = os.getenv("NODE25B_PACK")
LOCK = json.loads((PUBLIC / "lock.json").read_bytes())


class TestProtocol(unittest.TestCase):
    def test_template_only(self):
        text = TEMPLATE.read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(sha(text), LOCK["schema_template_sha256"])
        self.assertEqual(text.count(b"/*BLIND_DATA*/null"), 1)
        for phrase in (
            b"uav0",
            b"initial_order",
            b"chosen_unknown",
            b"crosswalk",
            b"priority",
            b"original_target",
            b"fetch(",
            b"XMLHttpRequest",
            b"https://",
            b"data:image",
        ):
            self.assertNotIn(phrase, text)
        self.assertIn(b"connect-src 'none'", text)

    def test_denominators_against_history(self):
        rows = [
            r for r in read(ORIGINAL / "observed/quality.csv") if r["stage"] == "final"
        ]
        totals = {
            k: sum(int(r[k]) for r in rows)
            for k in (
                "events",
                "candidates",
                "accepted",
                "unknown",
                "skip",
                "direct",
                "wrong",
            )
        }
        self.assertEqual(list(totals.values()), [96, 248, 62, 31, 3, 28, 0])
        self.assertEqual(LOCK["unresolved_picks"], totals["unknown"])
        self.assertEqual(
            LOCK["groups_with_strict_intermediary_on_pick"], totals["skip"]
        )
        self.assertEqual(
            (LOCK["items"], LOCK["options"], LOCK["original_picks"]), (36, 92, 35)
        )
        self.assertEqual(LOCK["priority"] + LOCK["coverage"], 36)
        self.assertEqual(LOCK["targets_by_observations"], {"3": 3, "4": 1, "5": 32})

    def test_reject_unusable_exports(self):
        pack = dict(token="test", items=[{}] * 36)
        header = dict(schema=SCHEMA, token="test", rows=[])
        for raw in (
            b"",
            b"{}",
            b'{"rows":[],"rows":[]}',
            encode(header),
            encode(dict(header, token="wrong", rows=[{}] * 36)),
            encode(dict(header, rows=[{}] * 36)),
        ):
            with self.assertRaises(ValueError):
                validate(pack, raw)

    def test_complete_display_only(self):
        display_check([3, 1, 2], 1, 4)
        for invalid in ([], [1, 2], [1, 2, 2, 3], [True, 2, 3], [0, 1, 2], [1.0, 2, 3]):
            with self.assertRaises(ValueError):
                display_check(invalid, 1, 4)

    def test_excluded_direct_indices(self):
        for code in LETTERS:
            with self.assertRaises(ValueError):
                decision_check(code, set(LETTERS) - {code})
        with self.assertRaises(ValueError):
            decision_check(None, set())

    def test_strict_time_boundaries(self):
        # Geometry only. Touching either end does not qualify as an intermediate.
        shape = dict(
            options=[[[0], [3]]],
            zero=8,
            inside=[[], [[4], [7]], [[3], [6]]],
            middle=[[[2], [5]], [[4], [8]], [[7]]],
        )
        self.assertEqual(middle_names(shape, 0), ["B", "M3"])


@unittest.skipUnless(PACK, "Requires official local pack")
class TestPack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.keys = sealed(Path(PACK))
        cls.tasks = cls.data["items"]

    def test_fields_and_media(self):
        self.assertEqual(set(self.data), {"schema", "token", "items"})
        self.assertEqual(len({t["code"] for t in self.tasks}), 36)
        seen = set()
        for t in self.tasks:
            self.assertEqual(
                set(t),
                {"code", "frames", "zero", "focus", "options", "inside", "middle"},
            )
            for name in [t["code"], *t["frames"]]:
                self.assertRegex(name, r"^[0-9a-f]{24}$")
            seen.update(t["frames"])
        self.assertEqual(len(seen), LOCK["files"])
        self.assertEqual(
            seen, {p.stem for p in (Path(PACK) / "review/media").iterdir()}
        )

    def test_cases_and_selected_links(self):
        self.assertEqual(
            Counter(x["reason"] for x in self.keys),
            dict(open=6, missed=2, skip=3, conflict=2, coverage=23),
        )
        self.assertEqual(len({(x["seq"], x["target"]) for x in self.keys}), 36)
        self.assertEqual(len({x["seq"] for x in self.keys}), 5)
        for coverage, expected in [(True, (23, 60, 23, 23)), (False, (13, 32, 12, 8))]:
            subset = [x for x in self.keys if (x["reason"] == "coverage") == coverage]
            self.assertEqual(
                (
                    len(subset),
                    sum(len(x["ids"]) for x in subset),
                    sum(bool(x["chosen"]) for x in subset),
                    sum(x["unknown"] for x in subset),
                ),
                expected,
            )

    def test_coverage_and_intermediates(self):
        displays = 0
        for t, k in zip(self.tasks, self.keys, strict=True):
            self.assertEqual(t["focus"][0][0], t["zero"])
            self.assertEqual(t["focus"][-1][0] + 1, len(t["frames"]))
            self.assertEqual(len(t["options"]), len(k["ids"]))
            for j, opt in enumerate(t["options"]):
                self.assertEqual(len(opt), 5)
                self.assertLess(opt[-1][0], t["zero"])
                displays += len(t["frames"]) - opt[0][0]
                if t["inside"][j]:
                    self.assertEqual(t["inside"][j][-5:], opt)
            if k["reason"] == "skip":
                self.assertTrue(k["witnesses"])
                self.assertTrue(
                    set(k["witnesses"])
                    <= set(middle_names(t, LETTERS.index(k["chosen"])))
                )
                self.assertFalse(k["direct"])
            if k["reason"] == "missed":
                self.assertTrue(k["direct"])
                self.assertNotIn(k["chosen"], k["direct"])
        self.assertEqual(displays, LOCK["candidate_frame_positions"])


if __name__ == "__main__":
    unittest.main()
