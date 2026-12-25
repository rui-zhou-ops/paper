"""Apply held-development-site models to every tracker box. No reference used until verify()."""

from space1_geometry import cal, overlap
from space1_front import (
    catalog,
    source,
    DEV,
    ZipFile,
    PREFIX,
    INF,
    WORK,
    HERE,
    Path,
    sys,
    sha,
    json,
    save,
    defaultdict,
)
from space1_model import FEATURES, predict, threadpool_limits, joblib, pd, np


def project(data, params, plane):
    K, R, t, A, b = params
    O = -np.linalg.solve(R, t)
    inv = np.linalg.inv(K @ R)
    normal = np.array([-plane[0], -plane[1], 1])

    def xy(u, v, h):
        vec = np.column_stack((u, v, np.ones(len(u)))) @ inv.T
        div = vec @ normal
        factor = (plane[2] + h - normal @ O) / div
        factor[(div >= -1.0e-8) | (factor <= 0)] = np.nan
        hit = O + vec * factor[:, None]
        hit[:, 2] -= h
        return hit @ A[:2].T + b[:2], vec, factor

    def length(p):
        return np.sqrt((p * p).sum(axis=1))

    a = data.copy()
    u, v = a.u, a.v
    base, vec, t0 = xy(u, v, 0.8)
    foot = xy(u, v + a.h / 2, 0)[0]
    D = (base - xy(u, v, 0)[0]) / 0.8
    a["dist"] = length(base - ((A @ O) + b)[:2])
    a["sens"] = length(D)
    a["bearing"] = np.arctan2(vec[:, 1], vec[:, 0])
    a["ph"] = abs(t0 * a.h * np.linalg.norm(inv[:, 1]))
    a["pw"] = abs(t0 * a.w * np.linalg.norm(inv[:, 0]))
    a["aspect"] = a.w / a.h
    a["margin"] = np.minimum.reduce(
        [a.u - a.w / 2, 1920 - a.u - a.w / 2, a.v - a.h / 2, 1080 - a.v - a.h / 2]
    )
    a["edge"] = a.margin <= 3
    a["perpx"] = length(xy(u, v + 1, 0.8)[0] - base)
    a["sidepx"] = length(xy(u + 1, v, 0.8)[0] - base)
    a["gx"], a["gy"] = foot.T
    a["bx"], a["by"] = base.T
    a["dx"], a["dy"] = D.T
    return a


def apply(src, out):
    assert HERE.parents[1] not in out.resolve().parents
    units = catalog(src)
    planes = json.loads((WORK / "planes.json").read_bytes())
    keys = json.loads((WORK / "front.json").read_bytes())["sha"]
    folds = json.loads((WORK / "folds.json").read_bytes())["folds"]
    rows = []
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for k, rr in units.items():
            site, seq, s = k[1:].split("_")
            assert site in DEV
            file = source(k) / "sort.txt"
            assert keys[k] == sha(file)
            pred = defaultdict(dict)
            for line in file.read_text().splitlines():
                f, i, x, y, w, h, _ = map(float, line.split(","))
                pred[int(f)][int(i)] = (2 * x, 2 * y, 2 * (x + w), 2 * (y + h))
            owners = defaultdict(list)
            calibrations = {}
            for f, g in pred.items():
                r = rr[f - 1]
                tag = tuple(
                    z.getinfo(INF + r[c]).CRC
                    for c in [
                        "calib_camera_intrinsic_path",
                        "calib_virtuallidar_to_camera_path",
                        "calib_virtuallidar_to_world_path",
                    ]
                )
                if tag not in calibrations:
                    calibrations[tag] = cal(z, r)
                o = overlap(g)
                for tid, (l, t, x, y) in g.items():
                    owners[tag].append(
                        (
                            site,
                            seq,
                            s,
                            int(r["frame_id"]),
                            tid,
                            (l + x) / 2,
                            (t + y) / 2,
                            x - l,
                            y - t,
                            o[tid],
                        )
                    )
            for tag, batch in owners.items():
                raw = pd.DataFrame(
                    batch, columns="site seq section frame tid u v w h overlap".split()
                )
                rows.append(project(raw, calibrations[tag], planes[seq]["coef"]))
    a = pd.concat(rows, ignore_index=True)
    valid = np.isfinite(a[FEATURES].astype(float)).all(axis=1) & (a.sens > 1e-6)
    for site in DEV:
        assert set(folds[site]["training"]) == set(DEV) - {site}
        models = joblib.load(WORK / f"fold_{site}.joblib")
        g = a[valid & (a.site == site)]
        delta = predict(models["h"], g, FEATURES)
        a.loc[g.index, "effective_h"] = 0.8 + delta
        a.loc[g.index, "hx"] = g.bx + delta * g.dx
        a.loc[g.index, "hy"] = g.by + delta * g.dy
        a.loc[g.index, "r90"] = np.maximum(
            0, models["q"].predict(g[FEATURES].astype(float))
        )
    cols = (
        "site seq section frame tid u v w h gx gy bx by hx hy effective_h r90".split()
    )
    save(
        out / "development_positions.csv",
        a[cols]
        .sort_values(["site", "seq", "frame", "tid"])
        .to_csv(index=False, float_format="%.12g", lineterminator="\n")
        .encode(),
    )
    return a


def verify(a):
    ref = pd.read_pickle(WORK / "cv.pkl")
    keys = ["site", "seq", "frame", "tid"]
    g = ref.merge(
        a[keys + ["effective_h", "hx", "hy", "bx", "by", "r90"]],
        on=keys,
        how="left",
        validate="one_to_one",
    )
    diff = np.hypot(g.hx - g.bx + g.ex, g.hy - g.by + g.ey) - g.H
    print(
        len(a),
        int(a.hx.notna().sum()),
        len(g),
        diff.abs().max(),
        (g.r90 - g.radius).abs().max(),
    )
    assert (diff.abs() < 1e-6).all() and ((g.r90 - g.radius).abs() < 1e-6).all()


if __name__ == "__main__":
    with threadpool_limits(1):
        verify(apply(Path(sys.argv[1]), Path(sys.argv[2])))
