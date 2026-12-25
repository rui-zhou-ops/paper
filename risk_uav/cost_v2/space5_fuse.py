"""Fuse distinct terrain estimators and check a separate bounded annotation-domain assumption."""

from space3_motion import (
    HERE,
    KEY,
    DEV,
    read,
    hashed,
    save,
    norm,
    xy,
    add,
    scale,
    guard,
    PathSystem,
    threadpool_limits,
    Path,
    np,
    pd,
    json,
    sys,
)

PUBLIC = HERE / "results/space5"
PLAN = HERE / "SPACE5_PLAN.md"
P2 = HERE.parents[1] / "private_review/space2"
BOUND = ["H", "R", "T", "TA", "J", "Jm", "G", "K"]
CORE = [
    "H",
    "R",
    "T",
    "TA",
    "J",
    "Jm",
    "K",
    "G",
    "KB",
    "GB",
    "Y",
    "Equal",
    "Shrink",
    "Post",
    "Kv",
    "Kavg",
]
METHODS = CORE + [m + "B" for m in BOUND if m + "B" not in CORE] + ["K110", "Kpre"]


def weights(w2, w4):
    u = w4 / (1 + w4)
    assert np.all(w2 >= 0) and np.all(w4 >= 0)
    alpha = np.divide(u, w2 + u, out=np.zeros_like(u, dtype=float), where=w2 + u > 0)
    assert np.all((alpha >= 0) & (alpha <= 1))
    return alpha, u / (1 + w2)


def mix(first, second, a):
    return first + np.asarray(a).reshape(-1, 1) * (second - first)


def proxy(sens, perpx):
    return np.clip(
        np.sqrt(0.25 + (0.15 * np.asarray(sens)) ** 2 + np.asarray(perpx) ** 2), 0.5, 8
    )


def cap(x, c, r):
    e = x - c
    d = norm(e)
    ratio = np.minimum(1, np.asarray(r) / np.maximum(1e-10, d))
    p = x.copy()
    idx = d > r
    p[idx] = c[idx] + ratio[idx, None] * e[idx]
    assert np.all(norm(p - c) <= r + 1e-7)
    return p


def centers():
    orig = pd.read_pickle(P2 / "origins.pkl")
    allowed = read(HERE / "results/space2/split.csv")
    assert (
        set(orig.seq) == set(allowed.seq)
        and set(allowed.site) == set(DEV)
        and len(orig) == 7480
    )
    return orig


def domain(prior, c):
    targets = read(
        prior / "observations.csv", usecols=["site", "seq", "frame", "tx", "ty"]
    )
    assert len(targets) == 72525 and set(targets.site) == set(DEV)
    fold = {}
    for held in DEV:
        train = sorted(set(DEV) - {held})
        a = targets[targets.site.isin(train)].merge(
            c, on=["seq", "frame"], how="left", validate="many_to_one"
        )
        assert set(a.site) == set(train) and a.notna().all().all()
        fold[held] = dict(
            training=train, n=len(a), limit=np.hypot(a.tx - a.cx, a.ty - a.cy).max()
        )
    return fold


def attach(d):
    p = pd.read_pickle(P2 / "input_P.pkl")
    v = d[KEY].merge(
        p[KEY + ["sens", "perpx"]], on=KEY, how="left", validate="one_to_one"
    )
    assert v[KEY].equals(d[KEY])
    d["proxy"] = proxy(v.sens, v.perpx)
    d["alpha"], d["shrink"] = weights(d.local_mass.to_numpy(), d.mass4.to_numpy())
    return d


def run(fourth, prior, out):
    guard(out)
    prev = HERE / "results/space4/solver.json"
    assert json.loads(prev.read_bytes())["positions"] == hashed(
        fourth / "positions.csv"
    )
    d = attach(read(fourth / "positions.csv"))
    assert len(d) == 70232 and set(d.site) == set(DEV) and d.notna().all().all()
    path = PathSystem(d)
    logs = {}

    def solve(role, obs, s, v=0):
        result, status = path.fit(obs, s, v, 3, True)
        assert status["converged"]
        logs[role] = status
        add(d, role, result)

    r = xy(d, "R")
    l = xy(d, "L")
    y = mix(r, l, d.alpha)
    add(d, "Y", y)
    s = scale(d)
    solve("K", y, s)
    solve("G", y, d.proxy)
    solve("Equal", mix(r, l, 0.5), s)
    solve("Shrink", mix(r, l, d.shrink), s)
    solve("Kv", y, s, 20)
    solve("Kavg", mix(r, (l + xy(d, "L25") + xy(d, "L50")) / 3, d.alpha), s)
    add(d, "Post", mix(xy(d, "TA"), xy(d, "J"), d.alpha))
    # Freeze all open-domain estimates before reading the annotation-domain statistics.
    free = [m for m in CORE if m not in ("KB", "GB")]
    fields = KEY + [m + "_" + ax for m in free for ax in "xy"]
    save(out / "unbounded.csv", d[fields])
    c = centers()
    d = d.merge(c, on=["seq", "frame"], how="left", validate="many_to_one")
    assert d.notna().all().all()
    folds = domain(prior, c)
    d["limit"] = d.site.map({k: v["limit"] for k, v in folds.items()})
    lim = d.limit.to_numpy()
    origin = d[["cx", "cy"]].to_numpy()
    assert (lim > 0).all()
    for m in BOUND:
        add(d, m + "B", cap(xy(d, m), origin, lim))
    add(d, "K110", cap(xy(d, "K"), origin, 1.1 * lim))
    solve("Kpre", cap(y, origin, lim), s)
    assert len(METHODS) == len(set(METHODS))
    save(out / "positions.csv", d)
    save(
        PUBLIC / "solver.json",
        dict(
            previous=hashed(prev),
            input=hashed(fourth / "positions.csv"),
            plan=hashed(PLAN),
            solver=logs,
            domain=folds,
            unbounded=hashed(out / "unbounded.csv"),
            positions=hashed(out / "positions.csv"),
            methods=METHODS,
        ),
    )
    print(folds)
    print("All predictions", len(d), "methods", len(METHODS))


if __name__ == "__main__":
    with threadpool_limits(1):
        run(*map(Path, sys.argv[1:]))
