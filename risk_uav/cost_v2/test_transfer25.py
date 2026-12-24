"""Public 25C checks. Only mathematical counts and archived aggregate data."""

import unittest
from itertools import combinations, product
from fractions import Fraction
from math import comb
from transfer25 import (
    OUT,
    compute,
    render,
    sample,
    worst,
    release,
    needed,
    read,
    RESULTS,
)


class Transfer(unittest.TestCase):
    def test_sharp_middle_witness_bounds(self):
        # Enumerate joint event sets on a finite, uniform probability space.
        # Y occupies the first a atoms. Atoms outside Y contribute to neither
        # the joint masses nor direct support, so only subsets of Y matter.
        for a in range(6):
            for count in range(4):
                observed = {}
                for events in product(range(1 << a), repeat=count):
                    sizes = tuple(u.bit_count() for u in events)
                    union = 0
                    for u in events:
                        union |= u
                    observed.setdefault(sizes, set()).add(a - union.bit_count())
                for sizes, values in observed.items():
                    self.assertEqual(min(values), max(0, a - sum(sizes)))
                    self.assertEqual(max(values), a - max(sizes, default=0))

    def test_exchange_sharp_without_graph(self):
        for old_good in range(6):
            for old_bad in range(6):
                for k in range(1, 23):
                    cases = []
                    for keep_good in range(old_good + 1):
                        for keep_bad in range(old_bad + 1):
                            add = k - keep_good - keep_bad
                            for new_good in range(add + 1):
                                if 10 * (keep_bad + add - new_good) <= k:
                                    cases.append(
                                        (
                                            new_good,
                                            old_bad - keep_bad,
                                            old_good + old_bad - keep_good - keep_bad,
                                            add,
                                        )
                                    )
                    row = needed(k, old_good, old_bad)
                    optimum = tuple(
                        row[a]
                        for a in (
                            "min_new_strict",
                            "min_drop_bad",
                            "min_drop_total",
                            "min_new_total",
                        )
                    )
                    self.assertIn(optimum, cases)
                    self.assertEqual(optimum, tuple(min(c) for c in zip(*cases)))

    def test_all_fixed_size_samples(self):
        # Enumerate all failure positions. No simulated reviewers or outcomes.
        for total in range(2, 14):
            for n in range(1, total):
                m = total - n
                for r in range(min(n, 2) + 1):
                    tail = []
                    for d in range(total + 1):
                        hits = [
                            sum(i < n for i in c) for c in combinations(range(total), d)
                        ]
                        p = Fraction(sum(x <= r for x in hits), len(hits))
                        self.assertEqual(release(m, n, r, d), p)
                        tail.append(
                            Fraction(
                                sum(x <= r and 10 * (d - x) > m for x in hits),
                                len(hits),
                            )
                        )
                    self.assertEqual(max(tail), worst(m, n, r))
                    self.assertEqual(max(tail), tail[m // 10 + 1 + r])

    def test_designs_by_alternative_formula(self):
        for row in compute()["audit"]:
            r, m = row["r"], row["remain"]
            n = sample(m, r)
            self.assertEqual(n, row["audit"])
            for size in range(r, n + 1):
                N = size + m
                d = m // 10 + 1 + r
                count = sum(comb(d, x) * comb(N - d, size - x) for x in range(r + 1))
                self.assertEqual(20 * count <= comb(N, size), size == n)
                if r == 0:
                    self.assertEqual(
                        worst(m, size, 0), Fraction(comb(m, d), comb(N, d))
                    )
            for d in range(n + m + 1):
                bound = Fraction(
                    sum(
                        comb(d, x) * comb(m + n - d, n - x)
                        for x in range(max(0, d - m), min(r, d, d - 1 - m // 10) + 1)
                    ),
                    comb(n + m, n),
                )
                self.assertLessEqual(bound, worst(m, n, r))

    def test_unchanged_public_inputs(self):
        for node, where in [(24, "holdout"), (25, "expanded")]:
            self.assertEqual(
                len(read(RESULTS / where / "legacy" / "automatic.csv")), 41
            )
            self.assertEqual(
                len(read(RESULTS / where / "analysis" / "summary.csv")), 23
            )
        data = compute()
        self.assertEqual(len(data["exchange"]), 138)
        self.assertEqual(
            [r["auto"] for r in data["targets"]], [73, 101, 130, 87, 151, 215]
        )
        for k, rows in data.items():
            self.assertEqual(
                render(rows), (OUT / (k + ".csv")).read_text(encoding="utf-8")
            )

    def test_video_capacity_by_integer_reachability(self):
        # Independent relaxation: reachable (selected, maximal passes) by
        # number of videos where the historical predicted capacity is lifted.
        rows = read(RESULTS / "capacity" / "analysis" / "video.csv")
        for node in (24, 25):
            best = {(0, 0): 0}
            for v in rows:
                if int(v["node"]) != node:
                    continue
                updated = {}
                for (j, k), good in best.items():
                    for q in range(int(v["matching"]) + 1):
                        state = j + int(q > int(v["k"])), k + q
                        updated[state] = max(
                            updated.get(state, -1), good + min(q, int(v["strict_zero"]))
                        )
                best = updated
            for row in compute()["spread"]:
                if row["node"] == node:
                    valid = [
                        k
                        for (j, k), g in best.items()
                        if j <= row["at_most_videos"] and 10 * g >= 9 * k
                    ]
                    self.assertEqual(max(valid), row["auto_upper"])

    def test_refuse_empty_and_invalid(self):
        for args in ((0, 30, 0, 0), (11, 5, 6, 1), (11, 3, 2, 15)):
            with self.assertRaises(ValueError):
                release(*args)
        with self.assertRaises(ValueError):
            needed(0, 0, 0)


if __name__ == "__main__":
    unittest.main()
