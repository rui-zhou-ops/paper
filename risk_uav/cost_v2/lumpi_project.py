"""One fixed camera in Hannover. No per-vehicle reference input here."""

from fixed_pilot import HERE, LOCAL, HISTORY, WEIGHTS, sha
import json, os
import cv2
import numpy as np
import pandas as pd

if not __debug__:
    raise RuntimeError("Input and receipt checks require assertions")
D = LOCAL / "long_road"
B = HISTORY / "lumpi_long"
S = "lumpi_m4c6"
FRONT = B / "front" / S
PLAN = HERE / "LUMPI_PLAN.md"
VIDEO = D / "m4c6.mp4"
MAP = D / "HD_map_lumpi_polylines.csv"
META = D / "meta.json"
CLOUD = D / "scan1.ply"
W, H = 1640, 1232
SW, SH = 719, 540


def camera():
    a = json.loads(META.read_bytes())["session"]["68"]
    assert (a["experimentId"], a["deviceId"], a["fps"]) == (4, 6, 30.005)
    return [
        np.array(a[key])
        for key in ("intrinsic", "distortion", "extrinsic", "rvec", "tvec")
    ]


def timebase():
    v = cv2.VideoCapture(str(VIDEO))
    assert v.isOpened() and (v.get(3), v.get(4)) == (W, H)
    count = int(v.get(7))
    v.release()
    idx = np.rint(np.arange(8120) * 3.0005).astype(int)
    return count, idx[idx < count]


def road():
    data = CLOUD.read_bytes().split(b"end_header\n", 1)[1]
    p = np.frombuffer(data, dtype="3<f4,<u4,u1,u1,u1,<u2,<u2")["f0"].astype(float)
    x, y, z = p.T
    keep = (x * x + y * y < 40**2) & (z > -2.6) & (z < -1.8)
    A = np.c_[x, y, np.ones(len(z))]
    ok = keep.copy()
    for th in [0.20, 0.15, 0.10, 0.08, 0.08]:
        m = np.linalg.lstsq(A[ok], z[ok], rcond=None)[0]
        ok = keep & (abs(A @ m - z) < th)
    assert ok.sum() > 10000
    return m, int(ok.sum())


def xy(uv, coef, height):
    K, dist, T, _, _ = camera()
    ray = cv2.undistortPointsIter(
        np.ascontiguousarray(uv, dtype=float).reshape(-1, 1, 2),
        K,
        dist,
        None,
        None,
        (3, 40, 1e-11),
    ).reshape(-1, 2)
    V = np.c_[ray, np.ones(len(uv))] @ T[:3, :3].T
    O = T[:3, 3]
    normal = np.r_[-coef[:2], 1.0]
    denom = V @ normal
    s = (coef[2] + height - O @ normal) / np.where(denom < -1e-6, denom, np.nan)
    return O[:2] + s[:, None] * V[:, :2]


def prepare(idx):
    from new_tracks import run
    from attributes_vision import sequence

    folder = B / "frames" / S
    folder.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(B)
    from ultralytics import YOLO

    if not (FRONT / "frames.sha256").exists():
        v = cv2.VideoCapture(str(VIDEO))
        f = 0
        for i, j in enumerate(idx, 1):
            while f <= j:
                assert v.grab(), f
                f += 1
            ok, a = v.retrieve()
            assert ok
            a = cv2.resize(a, (SW, SH), interpolation=cv2.INTER_AREA)
            assert cv2.imwrite(str(folder / f"img{i:06d}.jpg"), a, [1, 97])
            if i % 2000 == 0:
                print("sampled", i, flush=True)
        v.release()
        run(B / "frames", WEIGHTS, B / "front", [S], {S: len(idx)}, {S: SW})
    (FRONT / "width.txt").write_text(str(SW))
    (FRONT / "size.txt").write_text(f"{W} {H}")
    (FRONT / "original.sha256").write_text(sha(VIDEO))
    if not (B / "views" / (S + ".npz")).exists():
        (B / "views").mkdir(exist_ok=True)
        sequence(B, S, len(idx), YOLO(str(WEIGHTS)), B / "views")


def freeze(n):
    from unittest.mock import patch
    from strata import FOLD
    from proximal_freeze import run, seal, read_locked
    from proximal_evidence import compute
    from holdout_model import predict, load_fitted
    from fixed_eval import group_tracks, rows, roots

    with patch.dict(FOLD, {S[:3]: 0}):
        if not (B / "locked").exists():
            seal(run(B, {S: n}), B / "locked")
    tab = read_locked(B / "locked", B / "locked")
    print(tab["roster"][["seq", "frames", "events"]], flush=True)
    if not (B / "evidence").exists():
        seal(compute(B, tab), B / "evidence")
    tab.update(read_locked(B / "evidence", B / "evidence"))
    if not (B / "pred").exists():
        seal(predict(tab, load_fitted(HISTORY / "node24/fit")), B / "pred")
    a = read_locked(B / "pred", B / "pred")["choices"]
    tr = group_tracks(rows(FRONT / "sort.txt"))
    return roots(tr, a.query("method=='net'"))


def inputs():
    return {p.name: sha(p) for p in [META, VIDEO, CLOUD, MAP, PLAN, WEIGHTS]}


def run_all():
    count, idx = timebase()
    B.mkdir(exist_ok=True)
    assert not (B / "receipt.json").exists()
    state = inputs()
    if not (B / "plan.json").exists():
        (B / "plan.json").write_text(json.dumps(state))
    assert state == json.loads((B / "plan.json").read_bytes())
    print("frames", count, len(idx), idx[-1], flush=True)
    prepare(idx)
    ids = freeze(len(idx))
    coef, support = road()
    df = pd.read_csv(FRONT / "sort.txt", names="frame raw_id x y w h conf".split())
    df["net_id"] = df.raw_id.map(ids).astype(int)
    df["source0"] = idx[df.frame - 1]
    df["sec"] = (df.frame - 1) / 10
    df["x1"] = df.x * W / SW
    df["y1"] = df.y * H / SH
    df["x2"] = (df.x + df.w) * W / SW
    df["y2"] = (df.y + df.h) * H / SH
    for key, h, v in [("ground", 0, df.y2), ("center", 0.80, (df.y1 + df.y2) / 2)]:
        df[[key + "_x", key + "_y"]] = xy(np.c_[(df.x1 + df.x2) / 2, v], coef, h)
    assert not df.duplicated(["frame", "net_id"]).any()
    df.to_csv(
        B / "pixels_world.csv", index=False, float_format="%.9f", lineterminator="\n"
    )
    files = [FRONT / (s + ".txt") for s in ("detections", "byte", "sort")]
    files += [B / k / "lock.json" for k in ("locked", "pred", "evidence")]
    files.append(B / "pixels_world.csv")
    receipt = dict(
        inputs=state,
        count=count,
        n=len(idx),
        plane=coef.tolist(),
        support=support,
        hashes={p.relative_to(B).as_posix(): sha(p) for p in files},
    )
    (B / "receipt.json").write_text(json.dumps(receipt, indent=2))
    print("sealed", len(df), df.net_id.nunique(), flush=True)


def sealed():
    meta = json.loads((B / "receipt.json").read_bytes())
    assert inputs() == meta["inputs"]
    for k, h in meta["hashes"].items():
        assert sha(B / k) == h, k
    return meta, pd.read_csv(B / "pixels_world.csv")


if __name__ == "__main__":
    cv2.setNumThreads(1)
    run_all()
