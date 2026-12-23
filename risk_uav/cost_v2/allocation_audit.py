"""Single-look finite-population planning for a NEW locked set. Never draws samples."""

from functools import lru_cache
import math

import numpy as np
from scipy.stats import hypergeom


@lru_cache(None)
def limits(N):
    """Largest a(n) with P(X<=a | K=a+floor((N-n)/10)+1) <= .05.

    When K increases by one, coupling the same draw increases X by at most
    one. Thus the boundary probability is nondecreasing in a. For larger K
    the event X<=a only gets less likely. See ALLOCATION.md.
    """
    if N < 2:
        return np.array([], dtype=int), np.array([], dtype=int)
    n = np.arange(1, N)
    h = (N - n) // 10 + 1
    lo, hi = np.full_like(n, -1), n.copy()
    while np.any(hi - lo > 1):
        mid = (lo + hi) // 2
        prob = hypergeom.cdf(mid, N, mid + h, n)
        valid = (mid >= 0) & (prob <= 0.05)
        # At the boundary compare integer counts directly, including equality.
        for i in np.flatnonzero(np.abs(prob - 0.05) < 1e-12):
            k, count = int(mid[i] + h[i]), int(n[i])
            num = sum(
                math.comb(k, j) * math.comb(N - k, count - j)
                for j in range(int(mid[i]) + 1)
            )
            valid[i] = 20 * num <= math.comb(N, count)
        lo, hi = np.where(valid, mid, lo), np.where(valid, hi, mid)
    return n, lo


def design(N, predicted_failures):
    """Uses predicted counts exclusively. No held-out labels or random draws."""
    if not 0 <= predicted_failures <= N:
        raise ValueError("Invalid planning count")
    n, a = limits(N)
    if not len(n):
        return N, -1
    expected = (N - n) * hypergeom.cdf(a, N, predicted_failures, n)
    i = np.argmax(expected)
    return (int(n[i]), int(a[i])) if expected[i] > 0 else (N, -1)


def assess(N, predicted_sum, observed_failures, total):
    """Analytic cost conditional on a fixed population. No real review assumed."""
    if not 0 <= observed_failures <= N <= total:
        raise ValueError("Invalid population")
    k_plan = math.ceil(predicted_sum)
    n, a = design(N, k_plan)
    if a < 0:
        worst = allow = expected = 0.0
    else:
        K = np.arange(N + 1)
        ceiling = np.minimum(a, K - ((N - n) // 10 + 1))
        worst = float(np.max(hypergeom.cdf(ceiling, N, K, n)))
        if worst > 0.05 + 1e-12:
            raise ArithmeticError("Unsafe certificate")
        allow = float(hypergeom.cdf(a, N, observed_failures, n))
        expected = float(hypergeom.cdf(a, N, k_plan, n))
    return dict(
        pool=N,
        predicted_ceiling=k_plan,
        reference_failures=observed_failures,
        inspect=n,
        max_fail=a,
        worst_unsafe=worst,
        pass_at_prediction=expected,
        pass_at_reference=allow,
        manual_on_pass=total - N + n,
        manual_on_failure=total,
        planned_manual=total - (N - n) * expected,
        reference_expected_manual=total - (N - n) * allow,
    )
