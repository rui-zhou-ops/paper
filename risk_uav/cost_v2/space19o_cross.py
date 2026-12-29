"""Recheck the new decisions with the nanometre solver after sealing. No retuning."""

from space19m_report import opened, save, Path, sys
from space19l_dev import feed, threadpool_limits
from space19m_search import make_data, T
from space19o_search import METHODS
from space18_refine import solve
import json
import space19o_search as test
from collections import Counter


def audit(root, src, out):
    L, _ = opened(src)
    counts = Counter()
    maximum = 0
    raw = test.local
    for x, (p, s, y, h, c) in zip(L, feed(root), strict=True):
        assert p == x["path"]
        data = make_data(y, h, c)
        if not data:
            continue
        _, _, _, D, Y, a, b, lo, hi = data
        seen = {}
        known = {(i, j) for m in METHODS[:2] for i, j, t in x[m].get("proof", [])}
        idx = {id(v): i for i, v in enumerate(Y)}

        def verify(i, j, tag, good):
            nonlocal maximum
            if (i, j) not in seen:
                l, r = solve(y[i:j], h[i : j - 1], ())
                assert 0 <= l <= r
                seen[i, j] = (l, r)
                counts["unique"] += 1
            l, r = seen[i, j]
            if good:
                assert l * T > hi * 10**9
                maximum = max(maximum, ((hi + T // 1000) * 10**9 - l * T + T - 1) // T)
            else:
                assert r * T <= lo * 10**9
            counts[tag] += 1

        def observe(Ys, *args):
            v, t = raw(Ys, *args)
            if t == "triple":
                i = idx[id(Ys[0])]
                verify(i, i + len(Ys), t, True)
            return v, t

        test.local = observe
        try:
            for m in METHODS[2:3]:
                u = x[m]
                assert json.loads(json.dumps(test.evaluate(m, data))) == u
                for i, j, t in u.get("proof", []):
                    if (i, j) not in known:
                        verify(i, j, "extra_negative", False)
                if u["W"] < x["w"]:
                    verify(u["A"], u["A"] + u["W"], "witness", True)
        finally:
            test.local = raw
    assert counts["witness"] == 87
    save(out / "cross.csv", [dict(**counts, maximum_nm_ceiling=maximum)])
    print(dict(counts), maximum)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with threadpool_limits(limits=1):
        audit(*map(Path, sys.argv[1:]))
