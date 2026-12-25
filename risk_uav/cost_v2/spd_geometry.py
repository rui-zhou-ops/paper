"""Diagnostic of a single visible stop line, and forward/inverse consistency."""

from spd_project import (
    sealed,
    read,
    calib,
    project,
    root,
    F,
    cv2,
    np,
    pd,
    sys,
    sha,
    hashlib,
)
from pypcd4 import PointCloud


def check(n):
    rec, ts, tab = sealed(n)
    ground = np.array(read(root(n) / "receipt.json")["ground"])
    delta = []
    coords = []
    digest = hashlib.sha256()
    for i, r in enumerate(rec, 1):
        par = calib(r)
        K, R, t, A, b = par
        for z in tab[tab.frame == i].itertuples():
            for px, h, expected in [
                ([(z.x1 + z.x2) / 2, z.y2], 0, [z.ground_x, z.ground_y]),
                (
                    [(z.x1 + z.x2) / 2, (z.y1 + z.y2) / 2],
                    0.80,
                    [z.center_x, z.center_y],
                ),
            ]:
                xyz = project(px, par, ground, h)
                assert np.allclose(xyz[:2], expected, rtol=0, atol=1e-6)
                p = np.linalg.solve(A, xyz - b) + [0, 0, h]
                uvw = K @ (R @ p + t)
                delta.append(np.linalg.norm(uvw[:2] / uvw[2] - px))
        if i > 6:
            continue
        digest.update((F / r["pointcloud_path"]).read_bytes())
        if i == 1:
            continue
        im = cv2.imdecode(np.fromfile(F / r["image_path"], np.uint8), 0)
        # A post hoc patch of one straight, unobstructed stop line on the near approach.
        x, y, z, intens = PointCloud.from_path(F / r["pointcloud_path"]).numpy().T
        good = (
            (x > 23.25)
            & (x < 24.4)
            & (y > -6.7)
            & (y < -4.6)
            & (z > -1.95)
            & (z < -1.45)
            & (intens > 0.24)
        )
        assert good.sum() >= 5
        points = []
        for u in range(1055, 1231):
            idx = np.where(im[700:750, u] >= 165)[0]
            if not 5 <= len(idx) <= 26:
                continue
            p = np.linalg.solve(A, project([u, 700 + idx.mean()], par, ground) - b)
            if -6.70 < p[1] < -4.60:
                points.append(p)
        assert len(points) > 80
        veh = np.array(points)[:, 0]
        coords.append(
            dict(
                scan=i,
                columns=len(veh),
                returns=good.sum(),
                camera_forward=np.median(veh),
                lidar_forward=np.median(x[good]),
                diff_m=abs(np.median(veh) - np.median(x[good])),
            )
        )
    print("clouds", digest.hexdigest(), "roundtrip_max", max(delta))
    stat = pd.DataFrame(coords)
    print(stat.to_string(index=False))
    print("median", stat.diff_m.median())
    stat.to_csv(
        root(n) / "stopline.csv",
        index=False,
        float_format="%.6f",
        mode="x",
        lineterminator="\n",
    )


if __name__ == "__main__":
    check(int(sys.argv[1]))
