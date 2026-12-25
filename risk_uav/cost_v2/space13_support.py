"""Exploratory sensor and neighbor consistency audit. Never used by the estimator."""

from space13_inputs import (
    cal,
    vehicles,
    xyz,
    manifest,
    ZipFile,
    PREFIX,
    Path,
    sys,
    np,
    pd,
    read,
    save,
    norm,
    guard,
)
from space1_ground import index, cloud
from space13_cuts import PUBLIC
from space13_audit import REF
from space3_motion import DEV


def probes(d):
    result = {}
    for _, g in d.groupby(["seq", "obj"]):
        z = g[g.K <= 10]
        for i, r in g[g.K > 10].iterrows():
            result[i] = -1
            if len(z):
                result[i] = (
                    z.assign(dx=(z.X - r.X).abs(), dt=(z.stamp - r.stamp).abs())
                    .sort_values(["dx", "dt", "frame"])
                    .index[0]
                )
    return result


def counts(pc, center, q):
    a = float(q["rotation"])
    c, s = np.cos(a), np.sin(a)
    u = pc - np.array(center)
    x, y, z = u.T
    dims = np.array([float(q["3d_dimensions"][k]) for k in "lwh"])
    delta = np.abs(np.column_stack((c * x + s * y, -s * x + c * y, z))) - dims / 2
    return [(delta.max(1) <= h).sum() for h in [0.3, 0.6]]


def extract(src, out):
    guard(out)
    d = read(out / "audit.csv")
    refs = read(out / "reference.csv")
    assert set(d.site) == set(refs.site) == set(DEV)
    pair = probes(d)
    unique = set(pair) | {i for i in pair.values() if i >= 0}
    wanted = {(d.seq.iat[i], d.frame.iat[i], d.obj.iat[i]) for i in unique}
    assert len(unique) == len(wanted)
    frames = {(s, f) for s, f, _ in wanted}
    groups, _ = manifest(src)
    idx = index(src)
    rec = []
    loc = []
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for seq, rr in groups.items():
            for j, r in enumerate(rr, 1):
                assert r["intersection_loc"][-2:] in DEV and r["sequence_id"] == seq
                f = int(r["frame_id"])
                c = vehicles(z, r, "label_camera_std_path")
                l = vehicles(z, r, "label_lidar_std_path")
                K, R, t, A, b = cal(z, r)

                def uv(x):
                    p = K @ (R @ x + t)
                    return p[:2] / p[2]

                if (seq, f) in frames:
                    pc, _ = cloud(src, r, idx)
                for obj, q in c.items():
                    li = l[obj]
                    a, e = map(lambda v: np.array(xyz(v)), [q, li])
                    bottom = (
                        lambda point, v: point[2] - float(v["3d_dimensions"]["h"]) / 2
                    )
                    rec.append(
                        [
                            seq,
                            f,
                            obj,
                            j,
                            *uv(a),
                            *uv(e),
                            bottom(a, q) - bottom(e, li),
                            *(A @ e + b)[:2],
                        ]
                    )
                    if (seq, f, obj) in wanted:
                        loc.append(
                            [seq, f, obj, *counts(pc, a, li), *counts(pc, e, li)]
                        )
    assert len(rec) == 72525 and len(loc) == len(unique)
    u = pd.DataFrame(
        rec, columns=REF + ["f", "cu", "cv", "lu", "lv", "floor_gap", "lx", "ly"]
    )
    z = refs.merge(u, on=REF, validate="one_to_one").sort_values(REF[::2] + ["frame"])
    z["gu"] = (z.xmin + z.xmax) / 2
    z["gv"] = (z.ymin + z.ymax) / 2
    g = z.groupby(["seq", "obj"])
    a = g[["stamp", "gu", "gv", "tx", "ty"]].shift()
    b = g[["stamp", "gu", "gv", "tx", "ty"]].shift(-1)
    dt0 = (z.stamp - a.stamp) / 1e6
    dt1 = (b.stamp - z.stamp) / 1e6
    ok = (dt0 > 0) & (dt1 > 0) & (dt0 <= 0.25) & (dt1 <= 0.25)
    for name in ["gu", "gv", "tx", "ty"]:
        z["interp_" + name] = ((a[name] * dt1 + b[name] * dt0) / (dt0 + dt1)).where(ok)

    def relative(dx, dy):
        return np.maximum(abs(dx) / (z.xmax - z.xmin), abs(dy) / (z.ymax - z.ymin))

    z["cross"] = relative(z.cu - z.lu, z.cv - z.lv)
    z["time"] = relative(z.gu - z.interp_gu, z.gv - z.interp_gv)
    z["drift"] = np.hypot(z.tx - z.interp_tx, z.ty - z.interp_ty)
    z["drift_l"] = np.hypot(z.lx - z.interp_tx, z.ly - z.interp_ty)
    z["ltime"] = relative(z.lu - z.interp_gu, z.lv - z.interp_gv)
    z["turn"] = np.hypot(z.gu - z.interp_gu, z.gv - z.interp_gv)
    z = z.drop(columns=["gu", "gv", "tx", "ty", "site", "stamp", "lag", "lidar"])
    q = d.merge(z, on=REF, how="left", validate="one_to_one").merge(
        pd.DataFrame(loc, columns=REF + ["a3", "a6", "l3", "l6"]),
        on=REF,
        how="left",
        validate="one_to_one",
    )
    assert len(q) == len(d) and q[REF].equals(d[REF]) and q.cross.notna().all()
    q["control"] = q.index.map(pair)
    q["lidar_error"] = np.hypot(q.K_x - q.lx, q.K_y - q.ly)
    q["interp_error"] = np.hypot(q.K_x - q.interp_tx, q.K_y - q.interp_ty)
    assert q.loc[sorted(unique), "a3"].notna().all()
    save(out / "support.csv", q)


def summarize(out):
    d = read(out / "support.csv")
    stats = []
    for site, h in [("all", d), *d.groupby("site")]:
        for sub, g in [
            ("all", h),
            ("single", h[~h.mixed]),
            ("mixed", h[h.mixed]),
            ("far", h[h.far]),
            ("near", h[~h.far]),
        ]:
            for name, w in [
                ("all", g),
                ("safe", g[g.K <= 10]),
                ("over10", g[g.K > 10]),
                ("over20", g[g.K > 20]),
            ]:
                if not len(w):
                    continue
                a = w.cross > 0.5
                b = w.floor_gap.abs() > 1
                c = w.time > 0.5
                stats.append(
                    dict(
                        site=site,
                        sub=sub,
                        band=name,
                        n=len(w),
                        cross=a.sum(),
                        bottom=b.sum(),
                        bracket=w.time.notna().sum(),
                        turn=c.sum(),
                        both=(a & c).sum(),
                        all3=(a & b & c).sum(),
                        any_flag=(a | b | c).sum(),
                        lidar_stable=(c & (w.ltime <= 0.5)).sum(),
                        drift1=(w.drift > 1).sum(),
                        lidar10=(w.lidar_error > 10).sum(),
                        lidar20=(w.lidar_error > 20).sum(),
                        interp10=(w.interp_error > 10).sum(),
                        interp20=(w.interp_error > 20).sum(),
                        med_cross=w.cross.median(),
                        med_turn=w.time.median(),
                        med_bottom=w.floor_gap.abs().median(),
                    )
                )
    save(PUBLIC / "consistency.csv", pd.DataFrame(stats))
    rows = []
    for name, w in [
        ("over10", d[d.K > 10]),
        ("over20", d[d.K > 20]),
        ("cross", d[(d.K > 10) & (d.cross > 0.5)]),
        ("other", d[(d.K > 10) & (d.cross <= 0.5)]),
    ]:
        j = w[w.control >= 0]
        for role, g in [
            ("tail", w),
            ("paired", j),
            ("control", d.loc[j.control.astype(int)]),
        ]:
            if not len(g):
                continue
            for size in ["3", "6"]:
                c, l = g["a" + size], g["l" + size]
                rows.append(
                    dict(
                        band=name,
                        role=role,
                        margin=int(size) / 10,
                        n=len(g),
                        unique=g.index.nunique(),
                        med_X=g.X.median(),
                        cross=(g.cross > 0.5).sum(),
                        bottom=(g.floor_gap.abs() > 1).sum(),
                        bracket=g.time.notna().sum(),
                        turn=(g.time > 0.5).sum(),
                        camera_median=c.median(),
                        lidar_median=l.median(),
                        both_zero=((c == 0) & (l == 0)).sum(),
                        camera_only=((c > 0) & (l == 0)).sum(),
                        lidar_only=((c == 0) & (l > 0)).sum(),
                        both_hit=((c > 0) & (l > 0)).sum(),
                        more_l=(l > c).sum(),
                        more_c=(c > l).sum(),
                        strong_l=((l >= 5) & (c == 0)).sum(),
                        strong_c=((c >= 5) & (l == 0)).sum(),
                    )
                )
    save(PUBLIC / "returns.csv", pd.DataFrame(rows))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:])
    extract(src, out)
    summarize(out)
