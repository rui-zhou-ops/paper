"""Local LUMPI assessment, after sealing. Save anonymous aggregates separately."""

from collections import defaultdict
from itertools import product
from unittest.mock import patch
from lumpi_project import (
    B,
    D,
    S,
    W,
    H,
    SW,
    SH,
    HERE,
    sealed,
    camera,
    sha,
    cv2,
    np,
    pd,
    timebase,
)
import fixed_eval
from proximal_freeze import read_locked

LABELS = D / "Label.csv"
OUT = B / "metrics"


def project_boxes(d):
    K, dist, T, r, t = camera()

    def uv(p):
        return cv2.projectPoints(np.ascontiguousarray(p), r, t, K, dist)[0].reshape(
            -1, 2
        )

    def depth(p):
        return (p - T[:3, 3]) @ T[:3, 2]

    xyz = d[["gx", "gy", "gz"]].to_numpy(float)
    x, y = uv(xyz).T
    keep = (depth(xyz) > 0) & (x >= 0) & (x < W) & (y >= 0) & (y < H)
    d = d.loc[keep].copy()
    if d.empty:
        return d
    xyz = xyz[keep]
    offsets = np.array(list(product([-0.5, 0.5], repeat=3)))
    box = d[["length", "width", "height"]].to_numpy()[:, None, :] * offsets
    dx, dy, dz = box.transpose(2, 0, 1)
    angle = d.angle.to_numpy()[:, None]
    c, s = np.cos(angle), np.sin(angle)
    corners = xyz[:, None, :] + np.stack((c * dx - s * dy, s * dx + c * dy, dz), axis=2)
    assert depth(corners).min() > 0
    pix = uv(corners.reshape(-1, 3)).reshape(-1, 8, 2)
    d[["left", "top"]] = np.maximum(pix.min(1), 0)
    d[["right", "bottom"]] = np.minimum(pix.max(1), [W, H])
    d["range_m"] = np.linalg.norm(xyz[:, :2] - T[:2, 3], axis=1)
    assert (d.right > d.left).all() and (d.bottom > d.top).all()
    return d


def reference(n):
    a = pd.read_csv(LABELS, usecols=range(16))
    a.columns = "time gid x y dx dy score kind points gx gy gz length width height angle".split()
    a["frame"] = np.rint(a.time * 10).astype(int) + 1
    assert np.max(abs((a.frame - 1) / 10 - a.time)) < 1e-6
    a = a[a.frame.le(n) & a.kind.isin([1, 4, 5]) & a.score.eq(4)].copy()
    # One repeated reference ID. Collapse identical 3-D poses irrespective
    # of point support. Omit both alternatives when the poses disagree.
    keys = ["frame", "gid"]
    poses = a.drop_duplicates(
        keys + ["kind", "gx", "gy", "gz", "length", "width", "height", "angle"]
    )
    conflict = poses.duplicated(keys, keep=False)
    print(
        "removed copies, conflicting rows, conflicts in view",
        len(a) - len(poses),
        conflict.sum(),
        len(project_boxes(poses[conflict])),
        flush=True,
    )
    a = poses[~conflict].copy()
    assert not a.duplicated(["frame", "gid"]).any()
    return project_boxes(a).sort_values(["gid", "frame"]), len(a)


def assess_links(ref, est):
    # Reuse the original endpoint audit, including the two historical controls.
    gt = defaultdict(dict)
    for f, g, x, y, u, v in ref[
        ["frame", "gid", "left", "top", "right", "bottom"]
    ].itertuples(index=False, name=None):
        gt[f][g] = (x * SW / W, y * SH / H, u * SW / W, v * SH / H)
    t, p = [read_locked(B / k, B / k) for k in ("locked", "pred")]
    rec = next(t["roster"].itertuples())
    assert rec.seq == S
    with patch.object(fixed_eval, "BASE", B), patch.object(
        fixed_eval, "reference", return_value=gt
    ):
        row, links = fixed_eval.evaluate(rec, p, fixed_eval.decisions(t, p), 0)
    raw = defaultdict(dict)
    for f, k, x, y, w, h in est[["frame", "raw_id", "x", "y", "w", "h"]].itertuples(
        index=False, name=None
    ):
        raw[f][k] = (x, y, x + w, y + h)
    pairs = [
        (f, g, k)
        for f in sorted(gt)
        for g, k in fixed_eval.match_frame(gt[f], raw[f]).items()
    ]
    assert len(pairs) == row["matched"], (len(pairs), row)
    return row, links, pd.DataFrame(pairs, columns=["frame", "gid", "raw_id"])


def measures(v):
    a = np.asarray(v, float)
    return dict(
        n=len(a),
        mean=a.mean(),
        median=np.median(a),
        p90=np.percentile(a, 90),
        rmse=np.sqrt(np.mean(a * a)),
        within2=np.mean(a <= 2),
        within1=np.mean(a <= 1),
    )


def by_vehicle(allref):
    out = []
    for g, d in allref.groupby("gid", sort=True):
        q = d[["gx", "gy"]].to_numpy()
        dist = np.linalg.norm(q, axis=1)
        extent = np.linalg.norm(q[-1] - q[0])
        crossing = bool(
            (np.diff(d.frame) == 1).all()
            and min(dist[0], dist[-1]) >= 20
            and min(dist) <= 15
            and extent >= 35
        )
        info = dict(
            gid=g,
            start=d.frame.iloc[0],
            end=d.frame.iloc[-1],
            frames=len(d),
            extent=extent,
            crossing=crossing,
            matched=d.raw_id.count(),
        )
        for name in ("raw", "net"):
            vc = d[name + "_id"].value_counts()
            info[name + "_dominant"] = int(vc.index[0]) if len(vc) else -1
            info[name + "_hits"] = int(vc.iloc[0]) if len(vc) else 0
            info[name + "_ids"] = len(vc)
        for key in ("ground", "center"):
            info[key + "_mean"] = d[key + "_m"].mean()
        out.append(info)
    return pd.DataFrame(out)


def save(x, name, dest=OUT):
    x.to_csv(
        dest / (name + ".csv"), float_format="%.10g", lineterminator="\n", index=False
    )


def main():
    meta, est = sealed()
    print("receipt checked", meta["n"], flush=True)
    ref, total = reference(meta["n"])
    print("corrected, in view", total, len(ref), flush=True)
    row, links, pairs = assess_links(ref, est)
    print(row, links, flush=True)
    allref = ref.merge(pairs, on=["frame", "gid"], how="left", validate="1:1").merge(
        est, on=["frame", "raw_id"], how="left", validate="m:1", suffixes=("_ref", "")
    )
    assert len(allref) == len(ref) and allref.net_id.count() == len(pairs)
    for key in ("ground", "center"):
        dx = allref[key + "_x"] - allref.gx
        dy = allref[key + "_y"] - allref.gy
        allref[key + "_m"] = np.hypot(dx, dy)
        t = camera()[2][:2, 3]
        allref[key + "_radial"] = (
            (allref.gx - t[0]) * dx + (allref.gy - t[1]) * dy
        ) / allref.range_m
    good = allref[["ground_m", "center_m"]].notna().all(axis=1)
    allref.loc[~good, ["ground_m", "center_m"]] = np.nan
    cars = by_vehicle(allref)
    byrange = []
    for region, d in [
        ("all", allref),
        ("near", allref.query("range_m<30")),
        ("middle", allref.query("30<=range_m<60")),
        ("far", allref.query("range_m>=60")),
    ]:
        v = d.dropna(subset=["ground_m", "center_m"])
        for key in ["ground", "center"]:
            byrange.append(
                dict(
                    region=region,
                    method=key,
                    reference=len(d),
                    matched=d.raw_id.count(),
                    radial=v[key + "_radial"].median(),
                    **measures(v[key + "_m"])
                )
            )
    tr = []
    for group, d in [("all", cars), ("crossing", cars[cars.crossing])]:
        for method in ("raw", "net"):
            hits = d[method + "_hits"]
            tr.append(
                dict(
                    group=group,
                    method=method,
                    cars=len(d),
                    seen=(d.matched > 0).sum(),
                    one80=(5 * hits >= 4 * d.frames).sum(),
                    full=(hits == d.frames).sum(),
                    fragmented=(d[method + "_ids"] > 1).sum(),
                    ground_avg=d.ground_mean.mean(),
                    center_avg=d.center_mean.mean(),
                )
            )
    _, idx = timebase()
    row.update(
        source_frames=meta["count"],
        max_dt_ms=max(abs(idx / 30.005 - np.arange(len(idx)) / 10)) * 1000,
        corrected=total,
        ground_valid=est.ground_x.notna().sum(),
        center_valid=est.center_x.notna().sum(),
        common=good.sum(),
        improved=(allref.center_m < allref.ground_m).sum(),
    )
    OUT.mkdir(exist_ok=True)
    save(allref, "reference_and_errors", B)
    save(cars, "vehicles", B)
    for name, rows in (
        ("errors", byrange),
        ("links", links),
        ("continuity", tr),
        ("counts", [row]),
    ):
        df = pd.DataFrame(rows)
        save(df, name)
        if name in ("errors", "continuity"):
            print(df.to_string(index=False))
    hashes = {
        **meta["inputs"],
        "Label.csv": sha(LABELS),
        "receipt.json": sha(B / "receipt.json"),
    }
    save(pd.DataFrame(hashes.items(), columns=["input", "sha256"]), "digests")
    print("evaluation complete", flush=True)


if __name__ == "__main__":
    main()
