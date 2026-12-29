"""19O. Preserve the 19M traversal, withholding cone calls at internal blocks only."""

from collections import Counter
from space19m_search import covers, offsets, screen, analytic, verdict
from space19n_search import local, drift, evaluate as old

METHODS = ("N2", "N4", "O1", "O2")


def refine(n, left, right, judge):
    """Return an incumbent plus an interval cover. A None response proves nothing."""
    w = right - left
    best = [left, w]
    neg = []

    def test(i, j, branch=False):
        ans, tag = judge(i, j, branch)
        if ans is False:
            neg.append((i, j, tag))
        return ans

    def leaf(i):
        while best[1] > 2:
            r = min(n - i, best[1] - 1)
            if r < 2 or test(i, i + r) is not True:
                break
            best[:] = [i, r]

    def visit(a, b):
        # inclusive block of starts, using clipped tails
        if a > b or best[1] <= 2:
            return
        if a == b:
            leaf(a)
            return
        j = min(n, b + best[1] - 1)
        if test(a, j, True) is False:
            return
        m = (a + b) // 2
        visit(a, m)
        visit(m + 1, b)

    # Split around the two ways of omitting an incumbent endpoint.
    # Bound each test length by 2w-2.
    for i in range(left, -1, -w):
        visit(max(0, i - w + 1), i)
    for i in range(left + 1, n - 1, w):
        visit(i, min(n - 2, i + w - 1))

    return best, neg, covers(n, best[1] - 1, neg)


def evaluate(m, data):
    assert m in METHODS
    if m in ("N2", "N4"):
        return old(m, data)
    if data is None:
        return old("N2", data)
    if m == "O2":
        return old("N2" if data[6] - data[5] <= 4 else "N4", data)
    y, h, c, D, Y, a, b, lo, hi = data
    k = Counter()
    if b - a > 2:
        E, t = offsets(data)

    def judge(i, j, branch):
        k["checked"] += 1
        tag = screen(E[i:j], t)
        if tag:
            k[tag] += 1
            return False, tag
        u = analytic(Y, h, D, i, j, lo, hi)
        if u is not None:
            k["analytic"] += 1
            return u, "analytic"
        val, tag = local(Y[i:j], h[i : j - 1], D, lo, hi)
        if tag:
            k[tag] += 1
            return val, tag
        if drift(Y[i:j], h[i : j - 1], D, E[i:j], t):
            k["drift"] += 1
            return False, "drift"
        if branch:
            k["split"] += 1
            return None, "split"
        return verdict(y, h, i, j, lo, hi, k), "solve"

    (A, W), neg, ok = refine(len(Y), a, b, judge)
    return dict(A=A, W=W, full=ok, proof=neg, **k)
