"""Exact completion of a forced segment, preserving the velocity and acceleration limits."""

from space18_rigidity import (
    proposal,
    verify,
    US,
    np,
    pd,
    paths,
    Path,
    sys,
    guard,
    save,
    Counter,
    threadpool_limits,
)
from space18_force import norm, le
from space7_bound import stencils
from space18_speed import cb, sp
from math import sqrt


def solve(y, h, i, k, anchor, slack):
    n = len(y)
    free = np.r_[np.arange(i), np.arange(k + 1, n)]
    fixed = np.arange(i, k + 1)
    r = len(free)
    B, u = stencils(np.array(h) / US, 30, 8)
    F = B[:, free]
    used = F.getnnz(axis=1) > 0
    B = B[used]
    F = F[used]
    assert r > 0
    R = sp.vstack([sp.eye(r), F], format="coo")
    cost = np.zeros(2 * r + 1)
    cost[-1] = 1
    J = sp.kron(-R, sp.eye(2), format="coo")
    m = R.shape[0]
    A = sp.csc_matrix(
        (
            np.r_[-np.ones(r), J.data],
            (
                np.r_[3 * np.arange(r), 3 * (J.row // 2) + 1 + J.row % 2],
                np.r_[np.full(r, 2 * r), J.col],
            ),
        ),
        shape=(3 * m, 2 * r + 1),
    )
    origin = anchor[0]
    b = np.column_stack(
        [
            np.r_[np.zeros(r), u[used] * (1 - slack)],
            np.vstack([origin - y[free], B[:, fixed] @ (anchor - origin)]),
        ]
    )
    s = cb.DefaultSettings()
    s.verbose = False
    s.max_threads = 1
    s.tol_gap_abs = s.tol_gap_rel = s.tol_feas = 1e-10
    z = cb.DefaultSolver(
        sp.csc_matrix((2 * r + 1, 2 * r + 1)),
        cost,
        A,
        b.ravel(),
        [cb.SecondOrderConeT(3)] * m,
        s,
    ).solve()
    return list(zip(free, np.asarray(z.x[:-1]).reshape(-1, 2) + origin))


def exact(h, z, W, D, Y, c, dx, dz):
    q = norm(dx, dz)
    # In units of 2W, point = (x,y)+b*d/|d|. Verify every row, even the forced ones.
    for (x, y, b), (u, v) in zip(z, Y):
        x -= 2 * (W // D) * u
        y -= 2 * (W // D) * v
        if not le(
            q, norm(x, y) + b * b - q - c * c, 2 * b * (x * dx + y * dz) + 2 * c * q
        ):
            return False

    def inside(x, y, b, R):
        return le(q, norm(x, y) + b * b - R * R, 2 * b * (x * dx + y * dz))

    vel = [[a - b for a, b in zip(r, l)] for l, r in zip(z, z[1:])]
    for v, p in zip(vel, h):
        if not inside(*v, 60 * p * (W // US)):
            return False
    for v, w, p, u in zip(vel, vel[1:], h, h[1:]):
        delta = [p * b - u * a for a, b in zip(v, w)]
        if not inside(*delta, 8 * p * u * (p + u) * (W // US**2)):
            return False
    return True


def extended(y, h, S, L):
    def complete(y, h, nm, i, k, z, W, D, Y, c, dx, dz):
        if nm + 1 < 1000 * L:
            return "lower"
        d = sqrt(norm(dx, dz))
        a = np.array(
            [
                [(x + b * (dx / d)) / (2 * W), (v + b * (dz / d)) / (2 * W)]
                for x, v, b in z[i : k + 1]
            ]
        )
        for slack in [1e-6, 1e-8]:
            out = solve(y, h, i, k, a, slack)
            zz = z[:]
            for index, (x, v) in out:
                zz[index] = (round(float(x) * (2 * W)), round(float(v) * (2 * W)), 0)
            if exact(h, zz, W, D, Y, c, dx, dz):
                return "added" + str(len(S))
        return "outside"

    return verify(y, h, S, complete)


def run(root, dest):
    guard(dest)
    raw = pd.read_csv(dest / "private_six.csv", dtype={"site": str})
    old = pd.read_csv(root / "space17/support.csv", dtype={"site": str}).set_index(
        "path"
    )
    tab = {}

    def add(tag, s, y, h, L, U):
        S = proposal(y, h)
        status, nm = extended(y, h, S, L)
        passed = status in ["zero", "pair", "triple", "added2", "added3"]
        if passed:
            assert nm <= 1000 * U and nm + 1 >= 1000 * L, (status, nm, L, U)
        group = "ge5" if L >= 5000000 else "lt5" if U < 5000000 else "boundary"
        for key in (s, "all"):
            for z in (group, "all"):
                ctr = tab.setdefault((tag, key, z), Counter())
                ctr[status] += 1
                ctr["items"] += 1
                ctr["proven"] += int(passed)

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
                    for k in "items proven zero pair triple added2 added3 lower speed inside outside unresolved".split()
                }
            )
        )
    df = pd.DataFrame(out)
    save(dest / "extend.csv", df)
    print(df[df.site == "all"].to_string(index=False))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
