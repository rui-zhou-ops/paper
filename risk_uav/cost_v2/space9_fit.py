"""Frozen angle-aware candidates. Reuse only the precomputed development positions and unlabelled P inputs."""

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
from space5_fuse import cap, P2
from space9_axis import solve

PUBLIC = HERE / "results/space9"
PLAN = HERE / "SPACE9_PLAN.md"
LOCK = HERE / "results/space5/solver.json"
BASE = ["H", "R", "T", "J", "Jm", "K", "Y", "G", "KB"]
METHODS = BASE + ["A", "A10", "A50", "Asep", "AG", "Av", "A15", "A6", "At", "AB"]


def run(fifth, out):
    guard(out)
    assert hashed(fifth / "positions.csv") == json.loads(LOCK.read_bytes())["positions"]
    fields = (
        KEY
        + ["path", "stamp", "proxy", "local_mass", "R_Q1", "limit", "cx", "cy"]
        + [m + "_" + c for m in BASE for c in "xy"]
    )
    d = read(fifth / "positions.csv", usecols=fields)
    p = P2 / "input_P.pkl"
    assert len(d) == 70232 and set(d.site) == set(DEV) and d.path.nunique() == 1627
    raw = pd.read_pickle(p)
    z = d[KEY].merge(
        raw[KEY + ["dx", "dy", "sens", "sidepx"]],
        on=KEY,
        how="left",
        validate="one_to_one",
    )
    assert z[KEY].equals(d[KEY]) and z.notna().all().all()
    u = -z[["dx", "dy"]].to_numpy() / z.sens.to_numpy()[:, None]
    add(d, "axis", u)
    op = PathSystem(d)
    s = scale(d)
    y = xy(d, "Y")
    gaps = np.diff(d.stamp.to_numpy()) / 1e6
    wt = (gaps[op.j] + gaps[op.j + 1]) / 0.2
    logs = {}

    def fit(role, floor=0.25, radial=s, **kw):
        side = np.minimum(radial, np.hypot(floor, 2 * z.sidepx.to_numpy()))
        if role == "repeat":
            side = radial
        if role == "A":
            d["long"] = radial
            d["short"] = side
        x, state = solve(op, y, u, radial, side, **kw)
        logs[role] = state
        print(role, state, flush=True)
        assert state["converged"]
        if role == "repeat":
            gap = norm(x - xy(d, "K")).max()
            state["equivalent"] = gap
            assert gap < 1e-5
        else:
            add(d, role, x)

    fit("repeat")
    fit("A")
    fit("A10", 0.10)
    fit("A50", 0.50)
    fit("Asep", independent=True)
    fit("AG", radial=d.proxy.to_numpy())
    fit("Av", speed=20.0)
    fit("A15", acc=1.5)
    fit("A6", acc=6.0)
    fit("At", weight=wt)
    add(d, "AB", cap(xy(d, "A"), d[["cx", "cy"]].to_numpy(), d.limit.to_numpy()))
    assert d.notna().all().all()
    save(out / "positions.csv", d)
    save(
        PUBLIC / "solver.json",
        dict(
            base=hashed(LOCK),
            plan=hashed(PLAN),
            geometry=hashed(p),
            methods=METHODS,
            solver=logs,
            positions=hashed(out / "positions.csv"),
            paths=d.path.nunique(),
            predictions=len(d),
        ),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run(*map(Path, sys.argv[1:]))
