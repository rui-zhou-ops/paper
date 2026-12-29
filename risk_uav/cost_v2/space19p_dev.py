"""Fixed development sample only. Never read earlier width answers here."""

from space19l_dev import (
    feed,
    check,
    audit,
    Path,
    sys,
    threadpool_limits,
    now,
    sha256,
    json,
)
from space19p_bounds import (
    UNIT,
    blocks,
    local_scores,
    upper,
    lower,
    mapping,
    classify,
    dot,
)
from math import isqrt, isfinite
import numpy as np
from scipy import sparse
import clarabel as cl


def candidate(A, k, eh):
    # Each nonempty output block has its own epigraph variable.
    terms = list(mapping(A, k))
    ids = [i for i, r in enumerate(terms) if r]
    n = k + len(ids)
    m = k + 1 + 3 * len(ids)
    obj = np.r_[np.zeros(k), np.ones(len(ids))]
    rhs = np.zeros(m)
    rhs[0] = 1
    I = []
    J = []
    X = []

    def add(i, j, x):
        I.append(i)
        J.append(j)
        X.append(x)

    for j in range(k):
        add(0, j, 1.0)
        add(1 + j, j, -1.0)
    for b, i in enumerate(ids):
        l = k + 1 + 3 * b
        add(l, k + b, -1.0)
        for j, v in terms[i]:
            for a in (0, 1):
                add(l + a + 1, j, -v[a] / eh)
    M = sparse.csc_matrix((X, (I, J)), shape=(m, n))
    cones = [cl.ZeroConeT(1), cl.NonnegativeConeT(k)] + [
        cl.SecondOrderConeT(3) for _ in ids
    ]
    settings = cl.DefaultSettings()
    settings.verbose = False
    settings.max_threads = 1
    settings.tol_feas = settings.tol_gap_rel = settings.tol_gap_abs = 1e-10
    res = cl.DefaultSolver(
        sparse.csc_matrix((n, n)), obj, M, rhs, cones, settings
    ).solve()
    assert all(map(isfinite, res.x + res.z))
    weights = [max(0, round(t * UNIT)) for t in res.x[:k]]
    if not sum(weights):
        weights = [1] * k
    dirs = [(0, 0)] * len(terms)
    for b, i in enumerate(ids):
        l = k + 2 + 3 * b
        x, y = [round(-t * UNIT) for t in res.z[l : l + 2]]
        den = max(UNIT, 1 + isqrt(x * x + y * y))
        dirs[i] = tuple((1 if w >= 0 else -1) * (abs(w) * UNIT // den) for w in (x, y))
        assert dot(dirs[i], dirs[i]) <= UNIT**2
    return weights, dirs, str(res.status)


def trial(h, c):
    start = now()
    A, Z, el, eh = blocks(h, c)
    k = len(A) - 3
    t1 = now()
    stats = local_scores(A, Z, el, eh)
    t2 = now()
    weights, dirs, status = candidate(A, k, eh)
    t3 = now()
    lo = lower(A, k, dirs)
    hi = upper(A, weights)
    result = classify(lo, hi, el, eh)
    assert not (stats["tilt"] and result == "accept")
    end = now()
    return dict(
        w=len(A),
        **stats,
        status=status,
        result=result,
        rel_gap=(hi - lo) * UNIT // el,
        times=[t1 - start, t2 - t1, t3 - t2, end - t3],
        weights=weights,
        directions=dirs
    )


def main(root, dest):
    assert dest.resolve().is_relative_to((root / "space19p/private").resolve())
    dest.mkdir(exist_ok=False, parents=True)
    raw = list(feed(root))
    assert len(raw) == 1141 and sum(len(y) for p, s, y, h, c in raw) == 58946
    for p, s, y, h, c in raw:
        assert audit(y, h, c) == len(c["S"])
        if c["S"]:
            assert check(y, h, c) == len(c["S"])
    out = [
        dict(path=p, site=s, **trial(h, c))
        for p, s, y, h, c in raw
        if c["S"] and c["S"][-1] - c["S"][0] >= 3
    ]
    assert len(out) == 568
    b = json.dumps(out, separators=(",", ":")).encode()
    (dest / "private.json").write_bytes(b)
    (dest / "lock.json").write_text(json.dumps(dict(sha256=sha256(b).hexdigest())))
    print("sealed", len(out), sha256(b).hexdigest())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with threadpool_limits(limits=1):
        main(*map(Path, sys.argv[1:]))
