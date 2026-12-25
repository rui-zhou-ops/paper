"""All contiguous windows >=5m range via hereditary bounds on nested intervals."""

from space16_data import *
import space16_triples as tri
from space16_branch import split3
import json

tri.D = 10**6
FLOOR = 5 * 10**6


def windows(y, h, base):
    n = len(y)
    count = n * (n + 1) // 2
    visited = pruned = 0
    keys = ["q2", "q3", "q4", "alternative", "gap4", "tiny"]
    u = dict.fromkeys(keys, 0)
    u.update(max_gap_lo=0, max_gap_hi=0)
    if base <= FLOOR:
        return dict(windows=count, visited=0, pruned=0, small=count, **u)
    marks = np.zeros((n, n), dtype="uint8")
    stack = [(0, n)]
    while stack:
        i, j = stack.pop()
        if i >= j or marks[i, j - 1]:
            continue
        visited += 1
        if visited > 5000:
            raise RuntimeError("per-path search guard")
        x = y[i:j]
        g = h[i : j - 1]
        l, v, _, w = tri.bound(x, g, range(j - i))
        if v <= FLOOR:
            a = marks[i:j, i:j]
            a[a == 0] = 1
            pruned += 1
            continue
        B, _ = stencils(np.array(g) / US, 30, 8)
        order = list(map(int, np.argsort(-norm(B.T @ w), kind="stable")))
        assert l > 0
        success = None
        for r in range(2, min(4, j - i) + 1):
            S = order[:r]
            a, b, _, _ = tri.bound(x, g, S)
            if v - a < 10000:
                success = (r, S, v - a)
                break
        if not success:
            # Try all small combinations in a pool. The true maximum is still bounded by branching.
            from itertools import combinations

            for S in combinations(order[:7], 4):
                a, b, _, _ = tri.bound(x, g, S)
                if v - a < 10000:
                    success = (4, S, v - a)
                    break
        if success:
            r, S, d = success
            p = i + min(S)
            q = i + max(S)
            a = marks[i : p + 1, q:j]
            a[a == 0] = r
            stack.extend([(i, q), (p + 1, j)])
        else:
            e, f, a, b, _ = split3(x, g, 4)
            low = max(l, e) - b
            high = min(v, f) - a
            assert high >= low and (high < 10000 or low >= 10000)
            if high < 10000:
                marks[i, j - 1] = 5
            elif min(f, v) <= FLOOR + 10000:
                marks[i, j - 1] = 7
            else:
                marks[i, j - 1] = 6
                u["max_gap_lo"] = max(low, u["max_gap_lo"])
                u["max_gap_hi"] = max(high, u["max_gap_hi"])
            stack.extend([(i, j - 1), (i + 1, j)])
    tags = marks[np.triu_indices(n)]
    assert np.min(tags) > 0
    for i, k in enumerate(keys, 2):
        u[k] = int((tags == i).sum())
    return dict(
        windows=count, visited=visited, pruned=pruned, small=int((tags == 1).sum()), **u
    )


def run(root):
    b = root / "space17"
    guard(b / "ranges")
    data = read(b / "support.csv").set_index("path")
    rows = []
    for p, s, m, y, h in paths(root):
        dest = b / "ranges" / f"{p}.json"
        if not dest.exists():
            z = windows(y, h, data.loc[p].hi)
            save(dest, dict(site=s, mixed=m, path=p, **z))
        rows.append(json.loads(dest.read_bytes()))
    q = pd.DataFrame(rows)
    save(b / "windows.csv", q)
    print(q.drop(columns=["path", "mixed"]).groupby("site").sum().T)
    print(q.visited.max(), q.max_gap_hi.max())


if __name__ == "__main__":
    run(Path(sys.argv[1]))
