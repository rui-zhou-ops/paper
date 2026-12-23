"""Structural invariants, integer optimization, accounting and optional raw replay."""

from itertools import product
from pathlib import Path
import os
import json
import unittest

from paths_freeze import PUBLIC, locked, digest, pd, np
from paths_structure import paths, components, structural, supported
from paths_opt import choose, prepare, packing
from paths_trial import design, validate
from paths_eval import run, held_reference, VIDEOS
from paths_diagnosis import reprice, held, historical
from paths_human import run as human_run


def read(k):
    return pd.read_csv(PUBLIC / (k + ".csv"))


class Structure(unittest.TestCase):
    def test_closure(self):
        spans = {1: (1, 5), 3: (6, 12), 2: (14, 20)}
        pos = {(1, 2), (1, 3)}
        for spans2, neg, edges, status, arcs in [
            (spans, set(), pos, "missing", [(1, 3)]),
            (spans, set(), pos | {(3, 2)}, "complete", [(1, 3), (3, 2)]),
            (spans, {(2, 3)}, pos, "contradiction", []),
            ({**spans, 2: (10, 15)}, set(), pos, "overlap", []),
            ({**spans, 2: (44, 50)}, set(), pos | {(3, 2)}, "missing", [(1, 3)]),
        ]:
            self.assertEqual(
                list(components(pos, neg, spans2, edges)), [([1, 3, 2], arcs, status)]
            )

    def test_reject_cycles_and_forks(self):
        for x in [[(1, 2), (2, 1)], [(1, 2), (1, 3)], [(1, 2), (3, 2)]]:
            with self.assertRaises(ValueError):
                paths(pd.DataFrame(x, columns=["old", "new"]))

    def test_shortcut_and_endpoint_switch(self):
        ends = {
            ("s", 1): (1, 5, 6, 6),
            ("s", 2): (6, 11, 6, 6),
            ("s", 3): (12, 16, 6, 7),
        }
        d = pd.DataFrame({"old": [1], "new": [3]})
        q = structural(d, "s", ends, supported(ends))
        self.assertEqual((q["skip"], q["clean_paths"]), (1, 0))
        q = structural(
            pd.DataFrame({"old": [1, 2], "new": [2, 3]}), "s", ends, supported(ends)
        )
        self.assertEqual(
            (q["skip"], q["multi"], q["clean_multi"], q["inferred"]), (0, 1, 0, 1)
        )

    def test_graph(self):
        spans = pd.DataFrame(
            [
                ("s", 1, 1, 5, 5),
                ("s", 2, 7, 12, 6),
                ("s", 3, 14, 19, 6),
                ("s", 4, 22, 23, 2),
            ],
            columns=["seq", "track", "first", "last", "length"],
        )
        d = pd.DataFrame(
            [(1, 2, 7, 0.96), (1, 3, 14, 0.99), (2, 3, 14, 0.86), (3, 4, 22, 0.999)],
            columns=["old", "new", "start", "p"],
        ).assign(bad=0.001, seq="s")
        g = prepare(d, spans)
        self.assertAlmostEqual(g.bridge.iloc[1], 0.86)
        self.assertFalse(g.live.iloc[3])
        result = choose(g, "path")
        self.assertEqual(paths(result), [[1, 2, 3]])
        self.assertEqual(len(choose(g[g.old == 2], "path")), 0)
        with self.assertRaises(ValueError):
            prepare(d.assign(audit="wrong"), spans)

    def test_packing(self):
        slots = [(1, 2, 3), (1, 4), (2, 5), (3, 6)]
        gains = np.array([0.95, 0.6, 0.45, 0.41])
        for cost, cap in [([9, 5, 5, 4], 10), ([-0.04, 0.02, 0.03, -0.04], 0)]:
            take = packing(slots, cost, cap, gains)

            def feasible(bits):
                used = [k for mask, row in zip(bits, slots) if mask for k in row]
                return len(set(used)) == len(used) and np.dot(bits, cost) <= cap

            best = max(
                np.dot(gains, bits)
                for bits in product([0, 1], repeat=4)
                if feasible(bits)
            )
            self.assertAlmostEqual(gains[take].sum(), best)


class Tables(unittest.TestCase):
    def test_accounting(self):
        a = read("automatic")
        self.assertTrue(a.events.eq(a.manual + a.auto).all())
        self.assertTrue(a.auto.eq(a.unknown + a.correct + a.wrong + a.returns).all())
        self.assertTrue(a[a.auto == 0].strict.isna().all())
        self.assertFalse(a.both.any())
        self.assertTrue(a.correct.ge(a.skip).all())
        self.assertEqual(a[a.method == "path"].auto.iloc[0], 4)
        q = read("priority_by_video")
        self.assertTrue((q.spent_s <= q.cap_s + 1e-6).all())
        self.assertTrue(q.manual.eq(q.relations + q.deferred).all())
        self.assertTrue(q.hits.eq(q.wrong + q.both).all())
        c = read("completion")
        np.testing.assert_allclose(
            c.completion_s, c.priority_s + c.deferred_s, atol=1e-5
        )
        np.testing.assert_allclose(c.completion_s, c.baseline_s + c.extra_s, atol=1e-5)
        b = read("bridges")
        self.assertTrue(b.n.eq(b.present + b.short + b.geometry).all())
        self.assertTrue(
            (b.n - b.present)
            .eq(b.absent_same + b.absent_different + b.absent_unclear)
            .all()
        )

    def test_metadata(self):
        lock = json.loads((PUBLIC / "lock.json").read_text())
        self.assertEqual(lock["roster"], digest(PUBLIC / "roster.csv"))
        self.assertEqual(dict(zip(read("roster").seq, read("roster").frames)), VIDEOS)
        self.assertEqual(sum(VIDEOS.values()), 4116)
        with self.assertRaises(ValueError):
            validate({"tag": "other", "rows": []}, pd.DataFrame(), "trial")

    @unittest.skipUnless(os.getenv("UAVDT_NODE15_ROOT"), "Local node 15 inputs")
    def test_replay(self):
        root = Path(os.environ["UAVDT_NODE15_ROOT"])
        archive = Path(os.environ["UAVDT_NODE14_ZIP"])
        tracks = Path(os.environ["UAVDT_NODE14_TRACKS"])
        folder = Path(os.environ["UAVDT_NODE14_LOCKED"])
        corrections = Path(os.environ["UAVDT_NODE14_CORRECTIONS"])
        answers = Path(os.environ["UAVDT_NODE14_ANSWERS"])
        t = locked(root / "locked")
        actual = run(t, root / "front", archive)
        actual["human"] = human_run(folder, tracks, archive, answers, corrections)
        actual["completion"] = reprice(t)
        actual["bridges"] = pd.concat(
            [
                historical(folder, tracks, archive, corrections),
                held(t, root / "front", archive),
            ],
            ignore_index=True,
        )
        for name, table in actual.items():
            pd.testing.assert_frame_equal(
                table.reset_index(drop=True),
                read(name),
                check_dtype=False,
                rtol=1e-8,
                atol=1e-8,
            )
        labels = held_reference(t["roster"], root / "front", archive, VIDEOS)
        trial = design(t, labels)
        f = root / "trial/design.csv"
        self.assertEqual(
            digest(f),
            "7770d1a5e38c514afc34c5d9ddfd35b9ec28bd0183c17ff32a082a62c0712aaf",
        )
        pd.testing.assert_frame_equal(trial, pd.read_csv(f))
