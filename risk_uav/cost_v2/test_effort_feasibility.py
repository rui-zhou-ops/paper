"""Independent small-population checks for the feasibility note."""
from fractions import Fraction
from math import comb
from unittest import TestCase
from effort_feasibility import (BATCHES, ROOT, audit_requirement, ceiling,
                                min_clean_audit, read_table, summarize)


class TestBounds(TestCase):
    def test_pruning(self):
        # Enumerate numbers of kept successes and kept failures.
        for size in range(45):
            for good in range(size + 1):
                largest = max(i+j for i in range(good+1) for j in range(size-good+1)
                              if 10*j <= i+j)
                self.assertEqual(ceiling(size, good), largest)
        with self.assertRaises(ValueError):
            ceiling(2, 3)

    def test_joint_risk(self):
        # Count all-clean *samples*, not sets of failures in the remainder.
        for m in range(1, 131):
            for size in (min_clean_audit(m)-1, min_clean_audit(m)):
                n = size - m
                worst = max(Fraction(comb(size-k, n), comb(size, n))
                            for k in range(size+1) if 10*k > m)
                self.assertEqual(worst <= Fraction(1, 20), size == min_clean_audit(m))

    def test_audit_requirement(self):
        # Brute force all design sizes up to 100 for small event counts.
        for b in (0, 9, 18, 32, 35, 39):
            brute = min((n + m - m//10, n+m, m)
                        for m in range(b+1, 101) for n in range(101-m)
                        if 20*comb(m+n-(m//10+1), n) <= comb(m+n, n))
            self.assertEqual(audit_requirement(b, 100), brute)

    def test_public_tables(self):
        saved = read_table(ROOT / 'effort' / 'feasibility.csv')
        self.assertEqual(len(saved), len(BATCHES))
        for (node, name), row in zip(BATCHES.items(), saved):
            result = summarize(node, name)
            self.assertEqual({k: str(v) for k, v in result.items()}, row)
            self.assertLessEqual(result['per_video_max'], result['pooled_max'])
            a = result['example_auto_5pct']
            self.assertLessEqual(20*(result['events']-a), 19*result['fixed_manual'])
            self.assertGreater(20*(result['events']-a+1), 19*result['fixed_manual'])
            self.assertEqual(result['example_good_5pct'], (9*a+9)//10)
        self.assertEqual((saved[-1]['pooled_net'], saved[-1]['per_video_net']), ('1', '0'))
