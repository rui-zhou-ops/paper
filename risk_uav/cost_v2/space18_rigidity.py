"""Post hoc analytic equality counts on all length-six windows and original paths."""

from space18_force import verify, US, test
from space18_orders import (
    paths,
    guard,
    save,
    Path,
    sys,
    pd,
    np,
    combinations,
    threadpool_limits,
)
from functools import lru_cache
from collections import Counter


@lru_cache(8)
def patterns(n):
    i, k = np.triu_indices(n, 1)
    if n < 3:
        return i, k, None
    return i, k, np.array(list(combinations(range(n), 3)), dtype=int).T


def proposal(y, h):
    n = len(y)
    if n < 2:
        return ()
    i, k, triples = patterns(n)
    t = np.r_[0, np.cumsum(h)] / US
    x, z = y.T
    v = np.hypot(x[i] - x[k], z[i] - z[k]) - 30 * (t[k] - t[i])
    w = int(v.argmax())
    best = v[w]
    S = (int(i[w]), int(k[w]))
    if triples is not None:
        a, b, c = triples
        p = t[b] - t[a]
        q = t[c] - t[b]
        j = (
            np.hypot(
                (p + q) * x[b] - q * x[a] - p * x[c],
                (p + q) * z[b] - q * z[a] - p * z[c],
            )
            / (p + q)
            - 4 * p * q
        )
        u = int(j.argmax())
        if j[u] > best:
            S = (int(a[u]), int(b[u]), int(c[u]))
            best = j[u]
    return S if best > 0 else ()


def run(root, dest):
    guard(dest)
    test()
    raw = pd.read_csv(dest / "private_six.csv", dtype={"site": str})
    old = pd.read_csv(root / "space17/support.csv", dtype={"site": str}).set_index(
        "path"
    )
    tab = {}

    def add(tag, s, y, h, L, U):
        S = proposal(y, h)
        status, nm = verify(y, h, S)
        passed = status in ["zero", "pair", "triple"]
        if passed:
            assert nm <= 1000 * U and nm + 1 >= 1000 * L, (status, nm, L, U)
        else:
            assert nm <= 1000 * U
        group = "ge5" if L >= 5000000 else "lt5" if U < 5000000 else "boundary"
        for key in (s, "all"):
            for z in (group, "all"):
                ctr = tab.setdefault((tag, key, z), Counter())
                ctr[status] += 1
                ctr["items"] += 1
                ctr["proven"] += int(passed)
                if S and S[0] == 0 and S[-1] == len(y) - 1:
                    ctr["spans"] += int(passed)

    j = 0
    with threadpool_limits(limits=1):
        for p, s, _, y, h in paths(root):
            z = old.loc[p]
            assert z.site == s and z.n == len(y)
            add("original", s, y, h, int(z.lo), int(z.hi))
            for i in range(len(y) - 5):
                assert raw.site.iat[j] == s
                add(
                    "six",
                    s,
                    y[i : i + 6],
                    h[i : i + 5],
                    int(raw.L.iat[j]),
                    int(raw.U.iat[j]),
                )
                j += 1
    assert j == 53732
    out = []
    for (tag, s, g), c in sorted(tab.items()):
        assert g != "boundary"
        out.append(
            dict(
                suite=tag,
                site=s,
                group=g,
                **{
                    k: c[k]
                    for k in "items proven zero pair triple spans speed inside outside unresolved".split()
                }
            )
        )
    df = pd.DataFrame(out)
    save(dest / "rigidity.csv", df)
    print(df[df.site == "all"].to_string(index=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
