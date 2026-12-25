"""Post hoc check against visible LiDAR returns, NOT 3D vehicle centre labels."""

import sys
from spd_project import sealed, calib, root, F, read, cv2, pd, np, sha
from pypcd4 import PointCloud
from sklearn.cluster import DBSCAN


def match_cloud(r, s):
    K, R, t, A, b = calib(r)
    cloud = PointCloud.from_path(F / r["pointcloud_path"]).numpy()[:, :3].astype(float)
    p = cloud[
        (cloud[:, 2] > -1.35)
        & (cloud[:, 2] < 0.6)
        & (cloud[:, 0] > 0)
        & (cloud[:, 0] < 105)
        & (abs(cloud[:, 1]) < 33)
    ]
    c = DBSCAN(eps=0.55, min_samples=3).fit_predict(p[:, :2])
    uv = cv2.projectPoints(p @ R.T + t, np.zeros(3), np.zeros(3), K, None)[0][:, 0]
    used = set()
    for z in s.itertuples():
        inside = (
            (uv[:, 0] > z.x1)
            & (uv[:, 0] < z.x2)
            & (uv[:, 1] > z.y1)
            & (uv[:, 1] < z.y2)
        )
        if not np.any(inside & (c >= 0)):
            continue
        cid = np.bincount(c[inside & (c >= 0)]).argmax()
        q = p[c == cid]
        ratio = inside[c == cid].mean()
        if len(q) < 35 or ratio < 0.60:
            continue
        assert cid not in used
        used.add(cid)
        # Extent centre of actual returns. A side or the roof can obscure the far surface.
        m = (np.max(q, axis=0) + np.min(q, axis=0)) / 2
        xy = (A @ m + b)[:2]
        yield dict(
            frame=z.frame,
            track=z.raw_id,
            points=len(q),
            fraction=ratio,
            clipped=min(z.x1, z.y1, 1920 - z.x2, 1080 - z.y2) < 2,
            dt_ms=(int(r["pointcloud_timestamp"]) - int(r["image_timestamp"])) / 1000,
            lidar_x=xy[0],
            lidar_y=xy[1],
            extent_x=np.ptp(q[:, 0]),
            extent_y=np.ptp(q[:, 1]),
            bottom=np.linalg.norm(xy - [z.ground_x, z.ground_y]),
            middle=np.linalg.norm(xy - [z.center_x, z.center_y]),
        )


def stats(x):
    return dict(
        n=len(x),
        mean=x.mean(),
        median=x.median(),
        p90=x.quantile(0.9),
        rmse=np.sqrt(np.mean(x**2)),
        within2=int((x <= 2).sum()),
        maximum=x.max(),
    )


def check(n):
    rec, ts, tab = sealed(n)
    out = []
    ground = np.array(read(root(n) / "receipt.json")["ground"])
    road = []
    for i, r in enumerate(rec[:6], 1):
        out.extend(match_cloud(r, tab[tab.frame == i]))
        if i > 1:
            q = (
                PointCloud.from_path(F / r["pointcloud_path"])
                .numpy()[:, :3]
                .astype(float)
            )
            x, y, z = q.T
            # Check slope on separate scans using median elevation in each 2 m cell.
            crop = (x > 12) & (x < 62) & (abs(y) < 12) & (z > -2.1) & (z < -1.25)
            d = pd.DataFrame(
                dict(
                    x=x[crop] // 2,
                    y=y[crop] // 2,
                    dz=(z - x * ground[0] - y * ground[1] - ground[2])[crop],
                )
            )
            a = d.groupby(["x", "y"]).dz.agg(["size", "median"])
            road.extend(a[a["size"] >= 5]["median"].abs().tolist())
    z = pd.DataFrame(out)
    z.to_csv(root(n) / "lidar_obs.csv", index=False, mode="x")
    results = []
    for k, x in [("all", z), ("interior", z[~z.clipped]), ("edge", z[z.clipped])]:
        for name in ["bottom", "middle"]:
            results.append(
                dict(group=k, anchor=name, vehicles=x.track.nunique(), **stats(x[name]))
            )
    report = pd.DataFrame(results)
    report.to_csv(
        root(n) / "returns.csv",
        index=False,
        float_format="%.6f",
        lineterminator="\n",
        mode="x",
    )
    print(report.to_string(index=False))
    print(
        z.groupby("track").agg(
            {"bottom": "mean", "middle": "mean", "clipped": "sum", "points": "min"}
        )
    )
    print(
        "road", len(road), np.percentile(road, [50, 90]), "dt ms", z.dt_ms.abs().max()
    )


if __name__ == "__main__":
    check(int(sys.argv[1]))
