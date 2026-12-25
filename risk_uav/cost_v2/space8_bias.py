"""Use nested out-of-site predictions for signed residual learning. No test answers in inputs."""

from space6_radius import (
    Context,
    DEV,
    KEY,
    HERE,
    LOCK,
    ALL,
    FEATURES,
    name,
    model,
    weights,
    read,
    hashed,
    save,
    guard,
    xy,
    norm,
    Path,
    pd,
    np,
    json,
    sys,
    threadpool_limits,
)
from space3_motion import add, PathSystem, scale
from space5_fuse import cap

PLAN = HERE / "SPACE8_PLAN.md"
PUBLIC = HERE / "results/space8"
FEATURES32 = ALL + ["radial_v", "signed_shift", "radial_gap"]
BASE = ["G", "K", "H", "R", "T", "Y", "J", "Jm", "KB"]
METHODS = BASE + ["D", "Dbase", "Dframe", "Dfull", "Dmeter", "DQ", "DB"]


def predict(w, held, d):
    train = sorted(set(DEV) - {held})
    test = w.pred[name(train)]
    z = w.cross(train, w.errors)
    assert set(z.site) == set(train) and set(test.site) == {held}
    assert not set(
        ["tx", "ty", "X", "matched", "obj", "direction", "error"]
    ).intersection(test.columns)
    assert test[KEY].equals(d.loc[d.site == held, KEY])
    assert not (set(FEATURES32) & set(KEY + ["stamp", "path"]))
    assert len(FEATURES32) == 32
    assert (z.sens > 0).all() and (test.sens > 0).all()
    assert np.abs(norm(xy(test, "axis")) - 1).max() < 1e-7
    for role in ["Y", "G"]:
        assert norm(xy(test, role) - xy(d.loc[test.index], role)).max() < 1e-5
    d.loc[test.index, ["axis_x", "axis_y", "sens"]] = test[["axis_x", "axis_y", "sens"]]
    for key, feats, radius, project in [
        ("delta", FEATURES32, 0.35, True),
        ("geo", FEATURES, 0.35, True),
        ("meter", FEATURES32, 5.0, False),
    ]:
        y = z.direction / z.sens if project else z.direction
        m = model(False).fit(
            z[feats].astype(float), y, sample_weight=weights(z, project)
        )
        vals = np.clip(m.predict(test[feats].astype(float)), -radius, radius)
        d.loc[test.index, key] = vals
    return dict(
        train=train,
        fit=len(z),
        predict=len(test),
        source={s: name(set(train) - {s}) for s in train},
    )


def run(fifth, out):
    guard(out)
    assert hashed(fifth / "positions.csv") == json.loads(LOCK.read_bytes())["positions"]
    fields = (
        KEY
        + ["path", "stamp", "proxy", "R_Q1", "local_mass", "limit", "cx", "cy"]
        + [m + "_" + c for m in BASE for c in "xy"]
    )
    d = read(fifth / "positions.csv", usecols=fields)
    assert len(d) == 70232 and set(d.site) == set(DEV)
    w = Context()
    info = {}
    for held in DEV:
        info[held] = predict(w, held, d)
        print(held, info[held], flush=True)
    assert d.notna().all().all()
    op = PathSystem(d)
    s = scale(d)
    axis = xy(d, "axis")
    y = xy(d, "Y")
    logs = {}

    def fit(m, offset):
        obs = y - axis * offset.to_numpy()[:, None]
        result, state = op.fit(obs, s if m == "DQ" else d.proxy, 0, 3, True)
        assert state["converged"]
        add(d, m, result)
        logs[m] = state

    med = d.groupby("path")[["delta", "geo", "meter"]].transform("median")
    d["radial"] = 0.5 * d.sens * med.delta
    fit("D", d.radial)
    fit("Dbase", 0.5 * d.sens * med.geo)
    fit("Dframe", 0.5 * d.sens * d.delta)
    fit("Dfull", d.sens * med.delta)
    fit("Dmeter", 0.5 * med.meter)
    fit("DQ", d.radial)
    add(d, "DB", cap(xy(d, "D"), d[["cx", "cy"]].to_numpy(), d.limit.to_numpy()))
    assert np.abs(d.radial / d.sens).max() <= 0.1750001
    save(out / "positions.csv", d)
    save(
        PUBLIC / "solver.json",
        dict(
            plan=hashed(PLAN),
            base=hashed(LOCK),
            folds=hashed(HERE / "results/space6/nested.json"),
            solver=logs,
            train=info,
            features=FEATURES32,
            positions=hashed(out / "positions.csv"),
            methods=METHODS,
        ),
    )
    print("Frozen", len(d), d.path.nunique())


if __name__ == "__main__":
    with threadpool_limits(1):
        run(*map(Path, sys.argv[1:]))
