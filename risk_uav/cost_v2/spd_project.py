"""V2X-Seq SPD single roadside camera. Image-only track decisions, one ground plane."""

from fixed_pilot import HERE, LOCAL, HISTORY, WEIGHTS, sha
import os, json, hashlib, sys
import numpy as np
import cv2
import pandas as pd

DATA = LOCAL / "spd_pilot"
F = DATA / "infrastructure-side"
PLAN = HERE / "SPD_PLAN.md"
SEQ = "spd_yizhuang09"
sys.path.insert(0, str(DATA / "packages"))
if not __debug__:
    raise RuntimeError("Run without -O to retain input and receipt checks")


def read(p):
    return json.loads(p.read_bytes())


def info(n):
    rec = read(F / "data_info.json")[:n]
    assert len(rec) == n and 1 <= n <= 251
    for i, v in enumerate(rec):
        assert (
            v["sequence_id"] == "0058"
            and v["intersection_loc"] == "yizhuang09"
            and str(v["camera_id"]) == "1"
        )
        assert v["image_path"] == f"image/{10699+i:06d}.jpg"
    ts = np.array([int(v["image_timestamp"]) for v in rec])
    assert (np.diff(ts) > 0).all()
    return rec, (ts - ts[0]) / 1e6


def root(n):
    return HISTORY / f"spd_pilot_{n}"


def calib(v):
    def extr(key):
        a = read(F / v["calib_virtuallidar_to_" + key + "_path"])
        return np.array(a["rotation"]), np.array(a["translation"]).reshape(3)

    K = np.array(read(F / v["calib_camera_intrinsic_path"])["cam_K"]).reshape(3, 3)
    return (K, *extr("camera"), *extr("world"))


def plane(v):
    from pypcd4 import PointCloud

    p = PointCloud.from_path(F / v["pointcloud_path"]).numpy()[:, :3].astype(float)
    x, y, z = p.T
    # Restrict fit to the carriageway. Robustify against vehicles and street furniture.
    keep = (x > 12) & (x < 62) & (np.abs(y) < 12) & (z > -2.1) & (z < -1.25)
    X = np.c_[x, y, np.ones(len(z))]
    mask = keep.copy()
    for delta in [0.15, 0.09, 0.07, 0.06, 0.06]:
        coef = np.linalg.lstsq(X[mask], z[mask], rcond=None)[0]
        mask = keep & (abs(X @ coef - z) < delta)
    assert mask.sum() > 500
    return coef


def project(uv, params, ground, h=0.0):
    K, R, t, A, b = params
    O = -np.linalg.solve(R, t)
    vec = np.linalg.solve(K @ R, [*uv, 1.0])
    norm = np.array([-ground[0], -ground[1], 1.0])
    if norm @ vec >= -1e-8:
        return np.full(3, np.nan)
    scale = (ground[2] + h - norm @ O) / (norm @ vec)
    p = O + scale * vec
    if scale <= 0:
        return np.full(3, np.nan)
    p[2] -= h
    return A @ p + b


def frame_hash(rec):
    dig = hashlib.sha256()
    for r in rec:
        for k in [
            "image_path",
            "calib_camera_intrinsic_path",
            "calib_virtuallidar_to_camera_path",
            "calib_virtuallidar_to_world_path",
        ]:
            dig.update((F / r[k]).read_bytes())
    return dig.hexdigest()


def track(n):
    from new_tracks import run
    from attributes_vision import sequence

    rec, ts = info(n)
    base = root(n)
    base.mkdir(exist_ok=True)
    if (base / "receipt.json").exists():
        raise FileExistsError("Predictions already frozen")
    os.environ["YOLO_CONFIG_DIR"] = str(base)
    from ultralytics import YOLO

    folder = base / "frames" / SEQ
    folder.mkdir(parents=True, exist_ok=True)
    plan = base / "plan.sha256"
    if not plan.exists():
        plan.write_text(sha(PLAN))
    assert plan.read_text() == sha(PLAN)
    front = base / "front" / SEQ
    if not (front / "frames.sha256").exists():
        for f, r in enumerate(rec, 1):
            im = cv2.imdecode(np.fromfile(F / r["image_path"], np.uint8), 1)
            assert im.shape == (1080, 1920, 3)
            im = cv2.resize(im, (960, 540), interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 97])
            assert ok
            (folder / f"img{f:06d}.jpg").write_bytes(buf.tobytes())
        run(base / "frames", WEIGHTS, base / "front", [SEQ], {SEQ: n}, {SEQ: 960})
    (front / "width.txt").write_text("960")
    (front / "size.txt").write_text("1920 1080")
    (front / "original.sha256").write_text(frame_hash(rec))
    if not (base / "views_done").exists():
        (base / "views").mkdir(exist_ok=True)
        sequence(base, SEQ, n, YOLO(str(WEIGHTS)), base / "views")
        (base / "views_done").write_text("1")
    print(n, ts[-1], len((front / "sort.txt").read_text().splitlines()), "observations")


def decide(n):
    from unittest.mock import patch
    from strata import FOLD
    from proximal_freeze import run, seal, read_locked
    from proximal_evidence import compute
    from holdout_model import predict, load_fitted
    from fixed_eval import group_tracks, rows, roots

    base = root(n)
    assert (base / "plan.sha256").read_text() == sha(PLAN)
    if (base / "receipt.json").exists():
        raise FileExistsError("Sealed")
    rec, ts = info(n)
    folder = base / "front" / SEQ
    files = [folder / (s + ".txt") for s in ("sort", "detections", "byte")]
    assert (folder / "original.sha256").read_text() == frame_hash(rec)
    tr = group_tracks(rows(files[0]))
    with patch.dict(FOLD, {"spd": 0}):
        if not (base / "locked").exists():
            seal(run(base, {SEQ: n}), base / "locked")
    tab = read_locked(base / "locked", base / "locked")
    files.append(base / "locked" / "lock.json")
    print(tab["roster"][["seq", "frames", "events"]], list(tab))
    if not (base / "evidence").exists():
        seal(compute(base, tab), base / "evidence")
    tab.update(read_locked(base / "evidence", base / "evidence"))
    files.append(base / "evidence" / "lock.json")
    if not (base / "pred").exists():
        seal(predict(tab, load_fitted(HISTORY / "node24/fit")), base / "pred")
    p = read_locked(base / "pred", base / "pred")
    files.append(base / "pred" / "lock.json")
    d = p["choices"].query("method=='net'")
    print("Net", len(d), "links")
    ids = roots(tr, d)
    ground = plane(rec[0])
    print("Ground", ground)
    cal = [calib(r) for r in rec]
    records = []
    for k, t in tr.items():
        for z in t:
            f = int(z[0])
            x, y, w, h = z[1:5] * 2
            a = project((x, y + h / 2), cal[f - 1], ground)
            b = project((x, y), cal[f - 1], ground, 0.8)
            records.append(
                [
                    f,
                    10698 + f,
                    ts[f - 1],
                    k,
                    ids[k],
                    x - w / 2,
                    y - h / 2,
                    x + w / 2,
                    y + h / 2,
                    *a[:2],
                    *b[:2],
                ]
            )
    coords = pd.DataFrame(
        records,
        columns="frame source sec raw_id net_id x1 y1 x2 y2 ground_x ground_y center_x center_y".split(),
    ).sort_values(["frame", "raw_id"])
    coords.to_csv(
        base / "pixels_world.csv",
        mode="x",
        index=False,
        float_format="%.8f",
        lineterminator="\n",
    )
    files.append(base / "pixels_world.csv")
    receipt = dict(
        n=n,
        plan=sha(PLAN),
        frames=frame_hash(rec),
        metadata=sha(F / "data_info.json"),
        cloud=sha(F / rec[0]["pointcloud_path"]),
        road_map=sha(DATA / "maps/yizhuang09.json"),
        ground=ground.tolist(),
        hashes={p.relative_to(base).as_posix(): sha(p) for p in files},
    )
    (base / "receipt.json").write_text(json.dumps(receipt, indent=2), newline="\n")


def sealed(n):
    base = root(n)
    rec, ts = info(n)
    r = read(base / "receipt.json")
    assert r["n"] == n and r["plan"] == sha(PLAN) and r["frames"] == frame_hash(rec)
    assert r["cloud"] == sha(F / rec[0]["pointcloud_path"]) and r["metadata"] == sha(
        F / "data_info.json"
    )
    assert r["road_map"] == sha(DATA / "maps/yizhuang09.json")
    for k, h in r["hashes"].items():
        assert h == sha(base / k)
    return rec, ts, pd.read_csv(base / "pixels_world.csv")


if __name__ == "__main__":
    n = int(sys.argv[1])
    cv2.setNumThreads(1)
    track(n)
    decide(n)
