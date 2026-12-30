"""Direct enumeration for every newly observed W < J. No branch pruning."""

from space19r_report import profile, save, Path, sys, NEW, threadpool_limits
from space19r_dev import inputs
from space19h_eval import sub
from itertools import combinations
from collections import defaultdict


def prove(y, h, k, W, J, t):
    N = tuple(range(len(y)))
    lo, hi = sub(y, h, N)
    assert 0 < lo <= hi
    checked = {}

    def q(S):
        if S not in checked:
            checked[S] = sub(y, h, S)
        return checked[S]

    def maxrad(subsets, side):
        return max(q(S)[side] for S in subsets)

    def small(w):
        for i in N:
            for tail in combinations(range(i + 1, min(i + w, len(y))), k - 1):
                yield (i,) + tail

    def windows(w):
        return (N[i : i + w] for i in range(len(y) - w + 1))

    # Supersets and interval extension cover all smaller cardinalities and widths.
    left = hi - min(maxrad(small(J), 0), maxrad(windows(W), 0))
    right = lo - max(
        maxrad(combinations(N, k - 1), 1),
        maxrad(small(J - 1), 1),
        maxrad(windows(W - 1), 1),
    )
    assert left < t <= right
    return left, right, len(checked)


def run(root, folder, out):
    R = profile(root, folder)
    G = defaultdict(list)
    for p, _, y, h in inputs(root):
        for t in NEW:
            k, w, j = R[p, t, "H2"]
            if w < j:
                G[t, k, w, j].append(prove(y, h, k, w, j, t))
    rows = []
    for (t, k, w, j), x in sorted(G.items()):
        rows.append(
            dict(
                um=t,
                k=k,
                W=w,
                J=j,
                count=len(x),
                left_open_um=max(v[0] for v in x),
                right_closed_um=min(v[1] for v in x),
                subsets=sum(v[2] for v in x),
            )
        )
    save(out, "conflict", rows)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required")
    with threadpool_limits(limits=1):
        run(*map(Path, sys.argv[1:]))
