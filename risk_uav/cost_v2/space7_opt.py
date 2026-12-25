"""Disjoint paired paths. Public output is restricted to aggregates."""

from concurrent.futures import ProcessPoolExecutor
import time
from space3_motion import (
    HERE,
    KEY,
    DEV,
    read,
    hashed,
    save,
    guard,
    Path,
    np,
    pd,
    json,
    sys,
)
from space7_bound import certify

PUBLIC = HERE / "results/space7"
PLAN = HERE / "SPACE7_PLAN.md"
LOCK = HERE / "results/space5/solver.json"


def load(prior, risk):
    assert hashed(risk / "positions.csv") == json.loads(LOCK.read_bytes())["positions"]
    cols = (
        KEY
        + ["path", "stamp"]
        + [m + "_" + k for m in ("Y", "K", "KB", "T", "R", "TA", "J") for k in "xy"]
    )
    d = read(risk / "positions.csv", usecols=cols)
    q = read(
        prior / "observations.csv", usecols=KEY + ["obj", "matched", "X", "tx", "ty"]
    )
    u = q[q.matched].merge(d, on=KEY, how="left", validate="one_to_one")
    assert len(u) == 58946 and u.notna().all().all() and set(u.site) == set(DEV)
    assert u.path.nunique() == 1141 and d.path.nunique() == 1627
    return d, u.sort_values(["path", "frame"]).reset_index(drop=True)


def inputs(u):
    for path, g in u.groupby("path"):
        y = g[["tx", "ty"]].to_numpy()
        ts = g.stamp.to_numpy()
        yield g.site.iloc[0], int(path), g.obj.nunique(), y, (ts - ts[0]) / 1.0e6


def task(args):
    site, path, nobj, y, t = args
    lo, hi, steps, code, maxviol = certify(y, t, steps=5)
    return dict(
        site=site,
        path=path,
        mixed=nobj > 1,
        n=len(y),
        lower=lo,
        upper=hi,
        it=steps,
        code=code,
        maxviol=maxviol,
    )


def run(prior, risk, out, jobs):
    guard(out)
    _, u = load(prior, risk)
    start = time.monotonic()
    tasks = sorted(inputs(u), key=lambda v: -len(v[3]))
    rows = []
    with ProcessPoolExecutor(jobs) as pool:
        for row in pool.map(task, tasks):
            rows.append(row)
            if len(rows) % 100 == 0 or len(rows) == 10:
                print(
                    "paths, elapsed seconds",
                    len(rows),
                    round(time.monotonic() - start, 2),
                    flush=True,
                )
        a = pd.DataFrame(rows).sort_values("path")
        near = a[
            (a.upper >= a.lower.max() - 1e-4)
            | (
                np.logical_or.reduce(
                    [(a.lower <= k) & (a.upper > k) for k in (2.0, 10.0, 20.0)]
                )
            )
        ]
        need = set(near[near.upper - near.lower > 1e-4].path)
        print("additional cuts", len(need), flush=True)
        for row in pool.map(refine, [v for v in tasks if v[1] in need]):
            idx = a.path == row["path"]
            assert idx.sum() == 1
            a.loc[idx, "lower"] = np.maximum(a.loc[idx, "lower"], row["lower"])
            a.loc[idx, "upper"] = np.minimum(a.loc[idx, "upper"], row["upper"])
            a.loc[idx, "it"] += row["it"]
            a.loc[idx, "code"] = np.maximum(a.loc[idx, "code"], row["code"])
            a.loc[idx, "maxviol"] = np.maximum(a.loc[idx, "maxviol"], row["maxviol"])
    assert len(a) == 1141 and (a.lower <= a.upper + 1e-6).all()
    save(out / "bounds.csv", a)
    print(a[["lower", "upper", "code"]].describe())
    save(
        PUBLIC / "numerical.json",
        dict(
            plan=hashed(PLAN),
            prior=hashed(LOCK),
            references=hashed(prior / "observations.csv"),
            bounds=hashed(out / "bounds.csv"),
            solves=len(a),
            refined=len(need),
            failed=int(a.code.ne(0).sum()),
            max_violation=a.maxviol.max(),
        ),
    )


def refine(args):
    site, path, nobj, y, t = args
    lo, hi, steps, code, maxviol = certify(y, t, steps=13)
    return dict(path=path, lower=lo, upper=hi, it=steps, code=code, maxviol=maxviol)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
