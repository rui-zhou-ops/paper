"""Node 14 checks. No human decisions are synthesized."""

import os
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from strata import (
    np,
    pd,
    PAIR,
    PUBLIC,
    ROLES,
    SCENARIOS,
    METHODS,
    allocate,
    structure,
    history,
    digest,
    freeze,
    locked,
    VIDEOS,
)
from strata_eval import evaluate, held_reference
from strata_timing import validate
from strata_evidence import diagnose, audit_floor


class TestStrata(unittest.TestCase):
    def test_conflict_pool(self):
        d = pd.DataFrame(
            [
                ["v", 1, 2, 1, 0.8, 0.95, 0.1],
                ["v", 3, 3, 1, 0.4, 0.95, 0.25],
                ["v", 4, 4, 1, 0.35, 0.96, 0.6],
                ["v", 1, 5, 8, 0.1, 0.55, 0.9],
            ],
            columns=PAIR + ["score", "identity", "risk"],
        )
        d["issue"] = d.risk / 4
        d["evidence"] = d.risk - d.issue
        t = structure(d)
        self.assertEqual(t.role.tolist(), ["H", "C", "C", "L"])
        self.assertEqual(t.schedulable.tolist(), [True, True, False, True])
        self.assertAlmostEqual(t.guard.iloc[0], 1.0)
        self.assertAlmostEqual(t.value.iloc[1], 0.075)
        with self.assertRaises(ValueError):
            structure(d.assign(audit="unavailable"))

    def test_optimum(self):
        rng = np.random.default_rng(1406)
        for roles in (
            "CCCLLLHHH",
            "LLLLLLLLLLCH",
            "HHHHHHHHHHHLL",
            "CL",
            "CCCCCCCCCCC",
        ):
            v = pd.DataFrame(dict(role=list(roles)), index=range(20, 20 + len(roles)))
            y = rng.random(len(v))
            for w, percent in SCENARIOS.values():
                for protect in (True, False):
                    take, cap = allocate(v, y, w, percent, protect)
                    price = np.where(v.role == "L", 1, w)
                    self.assertEqual(int(price.sum()) * percent // 100, cap)
                    best = 0
                    for k in range(min(cap, len(v)) + 1):
                        for subset in combinations(range(len(v)), k):
                            if sum(price[i] for i in subset) > cap:
                                continue
                            if protect and any(
                                sum(roles[i] == r for i in subset)
                                < roles.count(r) // 10
                                for r in ROLES
                            ):
                                continue
                            best = max(best, sum(y[i] for i in subset))
                    self.assertAlmostEqual(float(y[take - 20].sum()), best)

    def test_public_integrity(self):
        r = pd.read_csv(PUBLIC / "roster.csv")
        self.assertEqual(dict(zip(r.seq, r.frames)), VIDEOS)
        self.assertEqual(
            (len(r), r.frames.sum(), r.seq.str[:3].nunique()), (12, 11677, 7)
        )
        old = pd.read_csv(PUBLIC.parent / "separation/development_auto_by_video.csv")
        prev = pd.read_csv(PUBLIC.parent / "separation/held_roster.csv")
        self.assertFalse(set(r.seq) & (set(old.seq) | set(prev.seq)))
        a = pd.read_csv(PUBLIC / "automatic.csv").set_index("method")
        self.assertTrue((a.auto + a.manual == r.events.sum()).all())
        self.assertTrue((a.auto == a.correct + a.wrong + a.returns + a.unknown).all())
        self.assertTrue(a.loc[a.auto == 0, "strict"].isna().all())
        for method in ("global14", "matched14"):
            self.assertEqual(a.loc[method, "auto"], a.loc["protected", "auto"])
        v = pd.read_csv(PUBLIC / "auto_by_video.csv")
        self.assertTrue((v.mean_guard.dropna() <= 0.100000001).all())
        layers = pd.read_csv(PUBLIC / "layers.csv").set_index("role")
        self.assertEqual(
            layers.loc[[*ROLES, "missing"], "n"].sum(), a.loc["protected", "manual"]
        )
        self.assertEqual(
            layers.loc["H", "n"], layers.loc[["H_low_U", "H_high_U"], "n"].sum()
        )
        by = pd.read_csv(PUBLIC / "priority_by_video.csv")
        self.assertEqual(len(by), 12 * len(METHODS) * len(SCENARIOS))
        self.assertTrue((by.spent <= by.cap).all())
        self.assertTrue((by.hits == by.C_hit + by.L_hit + by.H_hit).all())
        self.assertTrue((by.n == by.C_n + by.L_n + by.H_n).all())
        for col in ("cap", "spent", "n", "hits"):
            agg = by.groupby(["scenario", "method"])[col].sum()
            summary = (
                pd.read_csv(PUBLIC / "priority.csv")
                .set_index(["scenario", "method"])
                .sort_index()
            )
            pd.testing.assert_series_equal(agg, summary[col])
        self.assertTrue((by.groupby(["seq", "scenario"]).cap.nunique() == 1).all())
        x = by.pivot(index=["seq", "scenario"], columns="method", values="expected")
        self.assertTrue((x.free + 1e-7 >= x.strata).all())
        self.assertTrue(
            (x.strata + 1e-7 >= x.drop(columns=["free", "strata"]).max(axis=1)).all()
        )

    def test_posthoc_bounds_and_quota(self):
        a = pd.read_csv(PUBLIC / "automatic.csv")
        floor = audit_floor(a)
        for r in floor.itertuples():
            n = r.remaining_auto
            self.assertLessEqual(10 * (n - r.correct), n)
            if r.min_return:
                self.assertGreater(10 * (n + 1 - r.correct), n + 1)
        detail = pd.read_csv(PUBLIC / "posthoc_matched.csv")
        pri = (
            pd.read_csv(PUBLIC / "priority.csv")
            .query("scenario=='primary'")
            .set_index("method")
        )
        self.assertTrue((detail.groupby(["quota", "role"]).n.nunique() == 1).all())
        for key in ("strata", "low_score"):
            d = detail[(detail.quota == key) & (detail.order == key)]
            self.assertEqual(d.hits.sum(), pri.loc[key, "hits"])
            self.assertEqual(d.n.sum(), pri.loc[key, "n"])
        reasons = pd.read_csv(PUBLIC / "posthoc_evidence.csv")
        self.assertTrue(
            (
                reasons[["short", "zero", "mixed", "few"]].sum(axis=1)
                == reasons.unknown
            ).all()
        )

    def test_incomplete_answers_rejected(self):
        with self.assertRaises(ValueError):
            validate({"tag": "", "rows": []}, pd.DataFrame())

    @unittest.skipUnless(
        os.getenv("UAVDT_NODE14_REVIEW"), "Original private records needed"
    )
    def test_historical(self):
        table = history(Path(os.environ["UAVDT_NODE14_REVIEW"]))
        self.assertEqual(
            table.to_csv(index=False, lineterminator="\n").encode(),
            (PUBLIC / "history.csv").read_bytes(),
        )

    @unittest.skipUnless(
        os.getenv("UAVDT_NODE14_TRACKS") and os.getenv("UAVDT_NODE14_ZIP"),
        "Private input files needed",
    )
    def test_reproduce(self):
        tracks = Path(os.environ["UAVDT_NODE14_TRACKS"])
        archive = Path(os.environ["UAVDT_NODE14_ZIP"])
        with TemporaryDirectory() as temp:
            path = Path(temp) / "sealed"
            freeze(tracks, path)
            tables = locked(path)
            self.assertEqual(digest(path / "roster.csv"), digest(PUBLIC / "roster.csv"))
            q = tables["pilot"]
            self.assertEqual(len(q), 36)
            used = set()
            for _, g in q.groupby("pair"):
                self.assertEqual(g.seq.nunique(), 1)
                self.assertEqual(g.role.nunique(), 1)
                self.assertEqual(set(g.arm), {"full", "staged"})
                for r in g.itertuples():
                    ids = {(r.seq, i) for i in (r.new, r.winner, r.old)}
                    self.assertFalse(ids & used)
                    used.update(ids)
            labels = held_reference(tables["roster"], tracks, archive, VIDEOS)
            for key, t in evaluate(tables, labels).items():
                csv = t.to_csv(index=False, lineterminator="\n", float_format="%.10g")
                self.assertEqual(csv.encode(), (PUBLIC / (key + ".csv")).read_bytes())
            for key, t in diagnose(tables, tracks, archive).items():
                csv = t.to_csv(index=False, lineterminator="\n")
                self.assertEqual(csv.encode(), (PUBLIC / (key + ".csv")).read_bytes())
            with (path / "pilot.csv").open("a") as f:
                f.write("change")
            with self.assertRaises(ValueError):
                locked(path)


if __name__ == "__main__":
    unittest.main()
