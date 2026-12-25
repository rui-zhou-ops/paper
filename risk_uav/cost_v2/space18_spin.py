"""Periodically rotating references and finite subset separation, exploratory only."""

from space18_chain import *


def rot(a):
    return np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])


@lru_cache(maxsize=4000)
def minimax(S, alpha=0.08, mode="grid"):
    n = S[-1] + 1
    if mode == "linear":
        M = np.c_[np.ones(len(S)), S]
        D = [[0.0, 1.0]]
        v = [3.0]
    else:
        M = np.eye(n)[list(S)]
        D = operator(n - 1)
        v = [3.0] * (n - 1) + [alpha] * (n - 2)
    P = sp.vstack((M, sp.csr_matrix(D)))
    K = sp.kron(P, [[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
    a = sp.hstack(
        (
            K,
            sp.coo_matrix(
                (np.full(len(S), -1.0), (np.arange(len(S)) * 3, [0] * len(S))),
                shape=(K.shape[0], 1),
            ),
        ),
        format="csc",
    )
    pr = cb.DefaultSettings()
    pr.verbose = False
    pr.max_threads = 1
    pr.tol_gap_abs = pr.tol_gap_rel = pr.tol_feas = 1e-9
    size = a.shape[1]
    b = np.c_[np.r_[np.zeros(len(S)), v], np.zeros((P.shape[0], 2))]
    solver = cb.DefaultSolver(
        sp.csc_matrix((size, size)),
        np.r_[np.zeros(size - 1), 1.0],
        a,
        b.ravel(),
        [cb.SecondOrderConeT(3)] * P.shape[0],
        pr,
    )

    def solve(y):
        b[: len(S), 1:] = y
        solver.update(b=b.ravel())
        q = solver.solve()
        x = np.array(q.x[:-1]).reshape(-1, 2)
        if mode == "linear":
            x = x[0] + np.arange(n)[:, None] * x[1]
        return q.x[-1], x

    return solve


def gap(y, S, alpha=0.08, mode="grid"):
    return minimax(tuple(i - S[0] for i in S), alpha, mode)(y[list(S)])


def profile(r, t, m, eps=0.1, alpha=0.08, mode="grid", start=90, stop=160):
    res = []
    for ang in np.arange(start, stop + 0.005, 0.5):
        a = np.deg2rad(ang * np.arange(m + 1))
        y = (t + eps + 0.03) * np.c_[np.cos(a), np.sin(a)]
        F = gap(y, tuple(range(r + 1)), alpha)[0]
        w = -1
        worst = ()
        for j in range(r - 1, m + 1):
            for B in combinations(range(1, j), r - 2):
                S = (0,) + B + (j,)
                e = gap(y, S, alpha, mode)[0]
                if e > w:
                    w = e
                    worst = S
            if j > r + 1 and res and F - w < max(res)[0] - 0.01:
                break
        res.append((F - w, float(ang), F, w, worst))
        if res[-1] == max(res):
            print(res[-1], flush=True)
    return sorted(res, reverse=True)


if __name__ == "__main__":
    print(
        profile(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), mode=sys.argv[4])[
            :8
        ]
    )
