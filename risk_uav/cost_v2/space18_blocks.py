"""Optimise isolated obstructions over anchor gaps. Search is not an optimality test."""

from space18_chain import *
from space17_find import build
from space17_construct import integer
import space17_verify as proof


def starts(r, t, m, a, idx):
    rng = np.random.default_rng(81284 + idx)
    old = json.loads((HERE / "results/space17/witnesses.json").read_bytes())
    choices = [z for z in old if z["r"] == r and z["t"] == t]
    choice = choices[(idx // 2) % len(choices)]
    n = choice["n"]
    u = np.array(choice["w"][n - 1 :]) / 1e16
    u = np.vstack((np.zeros(2), u, np.zeros(2)))
    base = np.array(choice["anchors"])
    pos = np.interp(np.arange(1, m), a, base)
    b = np.array([np.interp(pos, np.arange(n), q) for q in u.T]).T
    if idx % 2 == 1:
        alt = rng.standard_normal((r + 1, 2))
        alt[[0, -1]] = 0
        other = np.array([np.interp(np.arange(1, m), a, v) for v in alt.T]).T
        if idx % 4 == 1:
            b = other
        else:
            b += other * np.abs(b).max() * 0.25
    return np.vstack((np.zeros((m, 2)), b))


def seek(r, t, m, anchors, idx, steps):
    n = m + 1
    sol, d = build(n, r, t, False, anchors)
    w = starts(r, t, m, anchors, idx)
    B = operator(m)
    best = -1e5
    ans = None
    for it in range(steps):
        g = B.T @ w
        sol.update(q=np.r_[-g.ravel() / norm(g).sum(), np.zeros(d - n * 2)])
        z = sol.solve()
        if "Solved" not in str(z.status):
            break
        X = np.array(z.x).reshape(-1, n, 2)
        y = X[0]
        val = ((g * y).sum() - 3 * norm(w[:m]).sum() - 0.08 * norm(w[m:]).sum()) / norm(
            g
        ).sum() - t
        if val < best + 1e-8:
            break
        best = val
        ans = dict(
            t=t,
            n=n,
            r=r,
            anchors=anchors,
            w=w.tolist(),
            x=X.tolist(),
            val=best,
            trial=idx,
            steps=it,
        )
        _, _, _, _, w = cone(y, [100000] * m, 30, 8)
        if w is None:
            break
        w[m:] *= 0.5
        w *= np.sign(((B.T @ w) * y).sum())
    return ans


def pick(m, r, idx):
    rng = np.random.default_rng(45672 + idx)
    if m == r or idx < 2:
        return np.rint(np.linspace(0, m, r + 1)).astype(int).tolist()
    if idx % 5 == 0:
        b = [0, 1, m - 1, m]
        return sorted(b + rng.choice(range(2, m - 1), r - 3, replace=False).tolist())
    if idx % 5 == 2:
        a = 1 + (idx // 5) % max(1, m // r)
        b = sorted(set([0, a, m - a, m, m // 2]))
        return sorted(
            b
            + rng.choice(
                sorted(set(range(m + 1)) - set(b)), r + 1 - len(b), replace=False
            ).tolist()
        )
    return [0] + sorted(rng.choice(range(1, m), r - 1, replace=False).tolist()) + [m]


def sweep(folder, r, t, start, stop, step, trials, steps, offset):
    guard(folder)
    tic = time.perf_counter()
    for m in range(start, stop, step):
        best = -1
        for j in range(offset, offset + trials):
            p = folder / f"block_{r}_{t}_{m}_{j}.json"
            if p.exists():
                rec = json.loads(p.read_bytes())
            else:
                rec = seek(r, t, m, pick(m, r, j), j, steps)
                if not rec:
                    print("solver stop", r, t, m, j, flush=True)
                    continue
                if rec["val"] <= 1e-4:
                    continue
                try:
                    certified = integer(rec, False)
                except (AssertionError, OverflowError):
                    print("not certified", r, t, m, j, rec["val"], flush=True)
                    continue
                check = certified["strict_nm"] / proof.S
                rec["checked"] = check
                save(p, rec)
            if rec["checked"] > best:
                best = rec["checked"]
                print(
                    "best",
                    r,
                    t,
                    m,
                    j,
                    best,
                    rec["anchors"],
                    round(time.perf_counter() - tic, 2),
                    flush=True,
                )
        print("done", m, best, flush=True)


if __name__ == "__main__":
    sweep(Path(sys.argv[1]), *map(int, sys.argv[2:]))
