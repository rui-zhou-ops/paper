"""Prove E=B or E>B for the elementary lower bound B. Otherwise keep the case open."""

from space18_extend import *
from space18_force import maximum
from space18_refine import solve as precise


def check(y, h, S, L, U):
    status, nm = extended(y, h, S, L)
    if status in ("zero", "pair", "triple", "added2", "added3"):
        assert nm <= U * 1000 and nm + 1 >= L * 1000
        return status, "exact"
    key, val = maximum(y, h, S)
    assert key == S and val == nm
    if status in ("inside", "speed"):
        return status, "rigid"
    if nm + 1 <= L * 1000:
        return status, "strict"
    l, u = precise(y, h, ())
    if l >= nm + 1:
        return status, "fine"

    def complete(y, h, nm, i, k, z, W, D, Y, c, dx, dz):
        d = sqrt(norm(dx, dz))
        a = np.array(
            [
                [(x + b * (dx / d)) / (2 * W), (v + b * (dz / d)) / (2 * W)]
                for x, v, b in z[i : k + 1]
            ]
        )
        for slack in [1e-4, 1e-5, 1e-7, 3e-9, 1e-9, 1e-10, 0.0]:
            out = solve(y, h, i, k, a, slack)
            zz = z[:]
            for index, (x, v) in out:
                zz[index] = (round(float(x) * (2 * W)), round(float(v) * (2 * W)), 0)
            if exact(h, zz, W, D, Y, c, dx, dz):
                return "extra"
        return "open"

    return status, verify(y, h, S, complete)[0]


def run_check(root, dest):
    guard(dest)
    raw = pd.read_csv(dest / "private_six.csv", dtype={"site": str})
    old = pd.read_csv(root / "space17/support.csv", dtype={"site": str}).set_index(
        "path"
    )
    tab = {}
    todo = []

    def add(tag, s, y, h, L, U):
        S = proposal(y, h)
        status, method = check(y, h, S, L, U)
        if method == "open":
            todo.append((tag, s, y.tolist(), h, S, L, U))
        for site in (s, "all"):
            for group in ("all", "ge5" if L >= 5000000 else "lt5"):
                c = tab.setdefault((tag, site, group), Counter())
                c[method] += 1
                c[status] += 1
                c["items"] += 1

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
                if j % 5000 == 0:
                    print(j, tab["six", "all", "all"], flush=True)
    assert j == 53732
    import json

    with (dest / "private_open.json").open("x", encoding="utf8") as f:
        json.dump(todo, f)
    ref = pd.read_csv(dest / "extend.csv", dtype={"site": str})
    rows = []
    for a in ref.itertuples():
        c = tab[a.suite, a.site, a.group]
        assert c["exact"] == a.proven
        for (
            k
        ) in "items zero pair triple added2 added3 lower speed inside outside unresolved".split():
            assert c[k] == getattr(a, k)
        rows.append(
            dict(
                suite=a.suite,
                site=a.site,
                group=a.group,
                **{k: c[k] for k in "items exact extra rigid strict fine open".split()}
            )
        )
    df = pd.DataFrame(rows)
    save(dest / "closure.csv", df)
    print(df[df.site == "all"].to_string(index=False))


if __name__ == "__main__":
    run_check(Path(sys.argv[1]), Path(sys.argv[2]))
