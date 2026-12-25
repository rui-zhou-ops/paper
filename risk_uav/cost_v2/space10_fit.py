"""Frame-to-track apparent sizes on the L map and coarse unlabelled motion."""

from space3_motion import (
    DEV,
    KEY,
    HERE,
    read,
    hashed,
    save,
    xy,
    add,
    norm,
    PathSystem,
    scale,
    threadpool_limits,
    guard,
    Path,
    sys,
    json,
    pd,
    np,
)
from space5_fuse import cap, mix, proxy
from space4_fit import inputs, labels, WORK
from space1_model import FEATURES, fit, predict

PUBLIC = HERE / "results/space10"
PLAN = HERE / "SPACE10_PLAN.md"
LOCK = HERE / "results/space5/solver.json"
BASE = ["H", "R", "T", "J", "Jm", "K", "Y", "G", "KB", "D", "A"]
METHODS = BASE + ["W", "Wbox", "Wmove", "Wdirect", "Whalf", "Wraw", "WB"]
SIZE = []
for attribute in ("pw", "ph", "aspect"):
    SIZE += [
        attribute + "_" + s for s in ("middle", "relative", "iqr", "anchor", "ratio")
    ]
SIZE += "anchor_n anchor_dist from_h from_w box_n box_range median_overlap".split()
MOVE = "speed acc radial cosine turn duration shift".split()


def features(z):
    assert not set("tx ty X obj matched kind target".split()).intersection(z.columns)
    g = z.groupby("path")
    med = g.dist.transform("median")
    ok = (~z.edge.astype(bool)) & (z.overlap < 0.25) & (z.dist <= med)
    z["anchor_n"] = ok.groupby(z.path).transform("sum")
    z["anchor_dist"] = z.dist.where(ok).groupby(z.path).transform("median").fillna(med)
    z["box_n"] = g.dist.transform("size")
    z["box_range"] = g.dist.transform("max") - g.dist.transform("min")
    z["median_overlap"] = g.overlap.transform("median")
    for col in ("ph", "pw", "aspect"):
        values = z[col]
        p = col + "_"
        m = g[col].transform("median")
        a = values.where(ok).groupby(z.path).transform("median").fillna(m)
        z[p + "middle"] = m
        z[p + "relative"] = values / m
        z[p + "iqr"] = g[col].transform("quantile", q=0.75) - g[col].transform(
            "quantile", q=0.25
        )
        z[p + "anchor"] = a
        z[p + "ratio"] = values / a
        if col != "aspect":
            z["from_" + col[-1]] = np.clip((1 - a / values) * z.dist / z.sens, -1, 1)
    op = PathSystem(z)
    base = z[["bx", "by"]].to_numpy()
    s = proxy(z.sens, z.perpx)
    x, status = op.fit(base, s, 0, 3, True)
    assert status["converged"]
    vel = np.zeros_like(x)
    acc = np.zeros_like(x)
    i, j = op.i, op.j
    vel[i + 1] = op.diff(x, op.D1)
    first = i[i == op.start[i]]
    vel[first] = vel[first + 1]
    acc[j + 1] = op.diff(x, op.D2)
    axis = -z[["dx", "dy"]].to_numpy() / z.sens.to_numpy()[:, None]
    z["speed"] = norm(vel)
    z["acc"] = norm(acc)
    z["radial"] = (vel * axis).sum(axis=1)
    z["cosine"] = z.radial / np.maximum(0.1, z.speed)
    z["turn"] = g.bearing.transform("max") - g.bearing.transform("min")
    z["duration"] = (g.stamp.transform("max") - g.stamp.transform("min")) / 1e6
    z["shift"] = ((base - x) * axis).sum(axis=1)
    assert np.isfinite(z[FEATURES + SIZE + MOVE].astype(float)).all().all()
    return status


def run(fifth, eight, nine, out):
    guard(out)
    sources = {}
    for stage, path in [(5, fifth), (8, eight), (9, nine)]:
        lock = HERE / ("results/space%d/solver.json" % stage)
        assert (
            hashed(path / "positions.csv") == json.loads(lock.read_bytes())["positions"]
        )
        sources[str(stage)] = hashed(lock)
    fields = (
        KEY
        + ["path", "stamp", "local_mass", "R_Q1", "alpha", "limit", "cx", "cy"]
        + [m + "_" + c for m in BASE[:-2] + ["L"] for c in "xy"]
    )
    d = read(fifth / "positions.csv", usecols=fields)
    for path, m in [(eight, "D"), (nine, "A")]:
        cols = [m + "_x", m + "_y"]
        p = read(path / "positions.csv", usecols=KEY + cols)
        assert p[KEY].equals(d[KEY])
        d[cols] = p[cols]
    z = d[KEY + ["path", "stamp"]].merge(
        inputs("L"), on=KEY, how="left", validate="one_to_one"
    )
    assert z[KEY].equals(d[KEY]) and len(z) == 70232 and set(z.site) == set(DEV)
    solver = {"coarse": features(z)}
    d["duration"] = z.duration
    d["anchor_n"] = z.anchor_n
    q = pd.read_pickle(WORK / "cv.pkl")
    assert len(q) == 58946 and set(q.site) == set(DEV)
    configs = {
        "main": FEATURES + SIZE + MOVE,
        "box": FEATURES + SIZE,
        "move": FEATURES + MOVE,
    }
    estimates = {k: np.full((len(d), 2), np.nan) for k in configs}
    audit = {}
    for site in DEV:
        train = sorted(set(DEV) - {site})
        tr = labels(
            z[z.site.isin(train)], q.loc[q.site.isin(train)].reset_index(drop=True)
        )
        test = z[z.site == site]
        assert set(tr.site) == set(train) and site not in train
        audit[site] = dict(train=train, fit=len(tr), predict=len(test))
        for role, cols in configs.items():
            m = fit(tr, cols)
            h = predict(m, test, cols)
            estimates[role][test.index] = (
                test[["bx", "by"]].to_numpy()
                + h[:, None] * test[["dx", "dy"]].to_numpy()
            )
            print("held", site, role, "features", len(cols), len(test), flush=True)
    op = PathSystem(d)

    def smooth(m, y):
        result, st = op.fit(y, scale(d), 0, 3, True)
        assert st["converged"]
        add(d, m, result)
        solver[m] = st

    for k, role in [("main", "W"), ("box", "Wbox"), ("move", "Wmove")]:
        obs = mix(xy(d, "R"), estimates[k], d.alpha)
        if k == "main":
            add(d, "Wraw", obs)
        smooth(role, obs)
    smooth("Wdirect", estimates["main"])
    smooth("Whalf", 0.5 * (xy(d, "Y") + xy(d, "Wraw")))
    add(d, "WB", cap(xy(d, "W"), d[["cx", "cy"]].to_numpy(), d.limit.to_numpy()))
    assert d.notna().all().all()
    save(out / "positions.csv", d)
    save(
        PUBLIC / "solver.json",
        dict(
            sources=sources,
            plan=hashed(PLAN),
            methods=METHODS,
            solver=solver,
            folds=audit,
            features=configs,
            positions=hashed(out / "positions.csv"),
            paths=d.path.nunique(),
            predictions=len(d),
        ),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run(*map(Path, sys.argv[1:]))
