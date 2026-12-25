"""Analytic lower bounds from all ordered pairs and triples, with interval packing."""

from concurrent.futures import ProcessPoolExecutor
from space7_opt import (
    PUBLIC,
    PLAN,
    LOCK,
    load,
    KEY,
    HERE,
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
from space3_motion import xy, norm
from zipfile import ZipFile
from spd_inventory import PREFIX, INF

SCENARIOS = [
    ("main", 30.0, 8.0),
    ("strict", 20.0, 4.0),
    ("loose", 40.0, 12.0),
    ("speed", 30.0, np.inf),
]
TOL = 1e-7


def consistency(y, t):
    if len(t) < 2:
        return 0.0, 0.0
    h = np.diff(t)
    assert (h > 0).all()
    v = np.diff(y, axis=0) / h[:, None]
    a = 2 * np.diff(v, axis=0) / (h[1:] + h[:-1])[:, None]
    return norm(v).max(initial=0), norm(a).max(initial=0)


def fullrefs(src, prior):
    split = read(HERE / "results/space2/split.csv")
    allowed = dict(zip(split.seq, split.site))
    assert set(allowed.values()) == set(DEV) and len(allowed) == 49
    marks = []
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for r in json.loads(z.read(INF + "data_info.json")):
            s = r["sequence_id"]
            if s not in allowed:
                continue
            assert allowed[s] == r["intersection_loc"][-2:]
            f = r["frame_id"]
            (interval,) = [
                j
                for j, d in enumerate(r["valid_frames_splits"])
                if d["start_frame_id"] <= f <= d["end_frame_id"]
            ]
            marks.append((allowed[s], s, int(f), interval, int(r["image_timestamp"])))
    assert len(marks) == 7480
    m = pd.DataFrame(marks, columns=["site", "seq", "frame", "section", "stamp"])
    u = read(
        prior / "observations.csv",
        usecols=["site", "seq", "frame", "tx", "ty", "obj", "X"],
    )
    u = u.merge(m, on=["site", "seq", "frame"], how="left", validate="many_to_one")
    assert len(u) == 72525 and u.notna().all().all()
    by = ["site", "seq", "section", "obj"]
    u = u.sort_values(by + ["frame"]).reset_index(drop=True)
    seconds = u.groupby(by).stamp.diff() / 1e6
    assert (seconds.dropna() > 0).all()
    u["seg"] = (
        seconds.isna() | (seconds > 0.25) | (u.groupby(by).frame.diff() > 2)
    ).cumsum()
    return u


def analytic(y, t):
    n = len(y)
    h = np.diff(t)
    assert (h > 0).all()
    # latest admissible start, for each end and each cutoff
    lim = np.array([2.0, 10.0, 20.0]) + TOL
    v = np.array([s[1] for s in SCENARIOS])[:, None]
    a = np.array([s[2] for s in SCENARIOS])[:, None]
    end = np.full((4, 3, n), -1, dtype=int)
    maximum = np.zeros(4)
    tri = np.zeros(4)
    pairs = np.zeros(4)
    # For each left endpoint i, enumerate all k>i and all  i<j<k.
    if n > 1:
        jj, kk = np.triu_indices(n - 1, 1)
        old = 0
        for i in range(n - 1):
            delta = t[i + 1 :] - t[i]
            low = 0.5 * (norm(y[i + 1 :] - y[i]) - v * delta)
            pairs = np.maximum(pairs, low.max(axis=1))
            if i < n - 2:
                j = jj[old:] + 1
                k = kk[old:] + 1
                left = t[j] - t[i]
                right = t[k] - t[j]
                chord = y[j] - y[i] - (left / (left + right))[:, None] * (y[k] - y[i])
                e = norm(chord)
                prod = 0.5 * left * right
                # Rows are grouped by the middle index, scatter maxima by end k.
                for c in range(3):
                    eps = 0.5 * (e - a[c, 0] * prod)
                    tri[c] = max(tri[c], eps.max(initial=0))
                    np.maximum.at(low[c], k - i - 1, eps)
                old += n - 2 - i
            maximum = np.maximum(maximum, low.max(axis=1))
            block = end[:, :, i + 1 :]
            block[low[:, None, :] > lim[None, :, None]] = i
    # Earliest-finishing disjoint witness intervals. Taking the latest possible
    # left endpoint for each right endpoint loses no feasible interval here.
    last = np.full((4, 3), -1, dtype=int)
    count = np.zeros((4, 3), int)
    for k in range(n):
        take = end[:, :, k] > last
        count += take
        last[take] = k
    assert np.allclose(maximum, np.maximum(tri, pairs))
    rows = []
    for i, (name, _, _) in enumerate(SCENARIOS):
        rows.append(
            dict(
                scenario=name,
                pair=pairs[i],
                triple=tri[i],
                lower=maximum[i],
                count2=count[i, 0],
                count10=count[i, 1],
                count20=count[i, 2],
            )
        )
    return rows


def group_inputs(u, allref):
    u = u.copy()
    u["run"] = (u.path.ne(u.path.shift()) | u.obj.ne(u.obj.shift())).cumsum()
    for group, z, by in [
        ("fixed", u, "path"),
        ("split", u, "run"),
        ("reference", allref, "seg"),
    ]:
        for path, g in z.groupby(by):
            y = g[["tx", "ty"]].to_numpy()
            ts = g.stamp.to_numpy()
            t = (ts - ts[0]) / 1e6
            yield group, int(path), g.site.iloc[
                0
            ], y, t, g.X.to_numpy() >= 120, g.obj.nunique() > 1


def task(args):
    group, path, site, y, t, far, mixed = args
    rows = []
    for b, i in [("all", np.ones(len(t), bool)), ("120+", far)]:
        if not i.any():
            continue
        v, a = consistency(y[i], t[i])
        for r in analytic(y[i], t[i]):
            rows.append(
                dict(
                    group=group,
                    path=path,
                    site=site,
                    band=b,
                    n=i.sum(),
                    vmax=v,
                    amax=a,
                    mixed=mixed,
                    **r
                )
            )
    return rows


def hard(d, u):
    rows = []
    for group, z in [("all_predictions", d), ("paired", u)]:
        for path, g in z.groupby("path"):
            stamp = g.stamp.to_numpy()
            t = (stamp - stamp[0]) / 1e6
            for m in ["R", "Y", "TA", "T", "J", "K", "KB"] + (
                ["reference"] if group == "paired" else []
            ):
                y = g[["tx", "ty"]].to_numpy() if m == "reference" else xy(g, m)
                v, a = consistency(y, t)
                rows.append(
                    dict(
                        group=group,
                        path=path,
                        site=g.site.iloc[0],
                        n=len(y),
                        method=m,
                        vmax=v,
                        amax=a,
                    )
                )
    return pd.DataFrame(rows)


def run(src, prior, risk, out, jobs):
    guard(out)
    d, u = load(prior, risk)
    ref = fullrefs(src, prior)
    packed = []
    with ProcessPoolExecutor(jobs) as pool:
        tasks = sorted(group_inputs(u, ref), key=lambda x: -len(x[3]))
        for i, r in enumerate(pool.map(task, tasks, chunksize=4), 1):
            packed.extend(r)
            if i % 500 == 0:
                print("path groups", i, flush=True)
    tab = pd.DataFrame(packed).sort_values(["group", "band", "scenario", "path"])
    save(out / "witness.csv", tab)
    save(out / "hard.csv", hard(d, u))
    save(
        PUBLIC / "analytic.json",
        dict(
            plan=hashed(PLAN),
            prior=hashed(LOCK),
            references=hashed(prior / "observations.csv"),
            files={f: hashed(out / f) for f in ("witness.csv", "hard.csv")},
        ),
    )
    print(
        tab[(tab.band == "all") & (tab.scenario == "main")]
        .groupby("group")
        .agg(
            n=("n", "sum"),
            lower=("lower", "max"),
            count10=("count10", "sum"),
            count20=("count20", "sum"),
        )
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), int(sys.argv[5]))
