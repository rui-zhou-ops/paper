"""Shared pairing, camera geometry and additive diagnosis for development sites."""

from space1_front import (
    Path,
    ZipFile,
    PREFIX,
    INF,
    DEV,
    sha,
    SPLIT,
    OUT,
    WORK,
    HERE,
    HIST,
    catalog,
    source,
    save,
    sys,
    json,
    hashlib,
    Counter,
    defaultdict,
)
from fixed_eval import match_frame
import numpy as np
import pandas as pd

PLAN = HERE / "SPACE1_PLAN.md"


def norm(a):
    return np.linalg.norm(a, axis=1)


def cal(m, r):
    def extr(key):
        v = json.loads(m.read(INF + r["calib_virtuallidar_to_" + key + "_path"]))
        return np.array(v["rotation"]), np.array(v["translation"]).reshape(3)

    K = np.array(
        json.loads(m.read(INF + r["calib_camera_intrinsic_path"]))["cam_K"]
    ).reshape(3, 3)
    return K, *extr("camera"), *extr("world")


def geometry(tab, params, coef):
    df = tab.copy()
    K, R, t, A, b = params
    a, c, d = coef
    normal = np.array([-a, -c, 1.0])
    O = -np.linalg.solve(R, t)
    T = np.linalg.inv(K @ R)
    M = A[:2, :]

    def rays(p):
        return np.column_stack([p, np.ones(len(p))]) @ T.T

    def P(p, h):
        ray = rays(p)
        denom = ray @ normal
        with np.errstate(divide="ignore"):
            s = (d + h - normal @ O) / denom
        s[(denom >= -1e-8) | (s <= 0)] = np.nan
        return (O + s[:, None] * ray - [0, 0, h]) @ M.T + b[:2]

    def to2(x):
        pt = (x @ R.T + t) @ K.T
        return pt[:, :2] / pt[:, 2:]

    pos = df[["X", "Y", "Z"]].to_numpy()
    true = pos @ M.T + b[:2]
    px = df[["u", "v"]].to_numpy()
    gt = df[["gu", "gv"]].to_numpy()
    uv = to2(pos)
    bot = P(px + np.c_[np.zeros(len(df)), df.h / 2], 0)
    z = P(px, 0)
    baseline = P(px, 0.8)
    D = (baseline - z) / 0.8
    q = P(gt, 0.8)
    r = P(uv, 0.8)
    # Deterministic estimates and covariates below depend ONLY on the tracker and calibration.
    f = (d + 0.8 - normal @ O) / (rays(px) @ normal)
    physical_h = abs(f * df.h * np.linalg.norm(T[:, 1]))
    physical_w = abs(f * df.w * np.linalg.norm(T[:, 0]))
    df["ph"] = physical_h
    df["pw"] = physical_w
    df["aspect"] = df.w / df.h
    df["sens"] = norm(D)
    df["dist"] = norm(baseline - (M @ O + b[:2]))
    df["bearing"] = np.arctan2(rays(px)[:, 1], rays(px)[:, 0])
    df["perpx"] = norm(P(px + [0, 1], 0.8) - baseline)
    df["sidepx"] = norm(P(px + [1, 0], 0.8) - baseline)
    df["margin"] = np.minimum.reduce(
        [
            df.u - df.w / 2,
            1920 - df.u - df.w / 2,
            df.v - df.h / 2,
            1080 - df.v - df.h / 2,
        ]
    )
    df["edge"] = df.margin <= 3
    df["ok"] = np.isfinite(
        np.column_stack([bot, z, baseline, D, df.perpx, df.sidepx])
    ).all(1) & (norm(D) > 1e-6)
    # Outcome columns never used as features.
    for k, p in [("G", bot), ("Z0", z), ("B", baseline)]:
        df[k] = norm(p - true)
    e = baseline - true
    df["ex"], df["ey"] = e.T
    df["dx"], df["dy"] = D.T
    df["target"] = -(D * e).sum(1) / np.maximum((D * D).sum(1), 1.0e-15)
    df["along"] = np.abs(df.target) * norm(D)
    df["across"] = np.abs(D[:, 0] * e[:, 1] - D[:, 1] * e[:, 0]) / np.maximum(
        norm(D), 1e-9
    )
    df["du"] = df.u - df.gu
    df["dv"] = df.v - df.gv
    df["dz"] = pos @ normal - d - 0.8
    df["road_proxy"] = pos @ normal - d - df.height / 2
    df["height_proxy"] = df.height / 2 - 0.8
    # e = (Pobs - Prefbox) + (Prefbox - Prefcenter) + (Prefcenter - true)
    parts = {"det": baseline - q, "anchor": q - r, "surface": r - true}
    diag = np.isfinite(np.hstack(list(parts.values()))).all(1) & df.ok.to_numpy()
    df["diag"] = diag
    for k, m in parts.items():
        df[k + "_size"] = norm(m)
        df[k + "_dot"] = (e * m).sum(1)
    assert np.allclose(sum(parts.values())[diag], e[diag], atol=1e-8)
    derivative = ((pos - O) @ M.T) / ((pos - O) @ normal)[:, None]
    assert np.allclose(
        (-(derivative * df.dz.to_numpy()[:, None]) - 0.8 * M[:, 2])[diag],
        parts["surface"][diag],
        atol=1e-6,
    )
    df["road_dot"] = (-e * derivative * df.road_proxy.to_numpy()[:, None]).sum(1)
    df["height_dot"] = (-e * derivative * df.height_proxy.to_numpy()[:, None]).sum(1)
    df["axis_dot"] = (-e * 0.8 * M[:, 2]).sum(1)
    return df


def overlap(boxes):
    if not boxes:
        return {}
    a = np.array(list(boxes.values()))
    d = np.maximum(
        np.minimum(a[:, None, 2:], a[None, :, 2:])
        - np.maximum(a[:, None, :2], a[None, :, :2]),
        0,
    )
    fraction = d.prod(2) / np.maximum(1, (a[:, 2:] - a[:, :2]).prod(1))[:, None]
    np.fill_diagonal(fraction, 0)
    return dict(zip(boxes, fraction.max(1)))


def collect(src):
    units = catalog(src)
    front = json.loads((WORK / "front.json").read_bytes())
    assert sha(SPLIT) == front["split"]
    planes = json.loads((WORK / "planes.json").read_bytes())
    assert set(front["sha"]) == set(units)
    counts = []
    batches = []
    refs = []
    issues = Counter()
    dig = hashlib.sha256()
    with ZipFile(src / (PREFIX + ".zip")) as m:
        for k, rr in units.items():
            site, seq, section = k[1:].split("_")
            assert site in DEV
            path = source(k) / "sort.txt"
            assert sha(path) == front["sha"][k]
            preds = defaultdict(dict)
            for s in path.read_text().splitlines():
                f, i, x, y, w, h, _ = map(float, s.split(","))
                assert int(i) not in preds[int(f)]
                preds[int(f)][int(i)] = (2 * x, 2 * y, 2 * (x + w), 2 * (y + h))
            stats = Counter()
            bycal = defaultdict(list)
            params = {}
            for f, v in enumerate(rr, 1):
                token = tuple(
                    m.getinfo(INF + v[z]).CRC
                    for z in [
                        "calib_camera_intrinsic_path",
                        "calib_virtuallidar_to_camera_path",
                        "calib_virtuallidar_to_world_path",
                    ]
                )
                if token not in params:
                    params[token] = cal(m, v)
                    for a in params[token]:
                        dig.update(a.astype("<f8").tobytes())
                gt = {}
                labels = {}
                ids = set()
                data = m.read(INF + v["label_camera_std_path"])
                dig.update(data)
                for i, item in enumerate(json.loads(data)):
                    if item["type"].lower() not in {"car", "bus", "truck", "van"}:
                        continue
                    box = tuple(
                        float(item["2d_box"][col])
                        for col in ["xmin", "ymin", "xmax", "ymax"]
                    )
                    obj = int(item["track_id"])
                    if obj in ids:
                        issues["repeat_id"] += 1
                    ids.add(obj)
                    X, Y, Z = [float(item["3d_location"][col]) for col in "xyz"]
                    stat = (
                        site,
                        seq,
                        int(v["frame_id"]),
                        obj,
                        item["type"],
                        X,
                        Y,
                        Z,
                        float(item["3d_dimensions"]["h"]),
                        int(item["occluded_state"]),
                        int(item["truncated_state"]),
                    )
                    labels[i] = (stat, box)
                    if (
                        box[2] <= box[0]
                        or box[3] <= box[1]
                        or not np.isfinite(box).all()
                    ):
                        issues["invalid_box"] += 1
                    else:
                        gt[i] = box
                boxes = preds[f]
                pairs = (
                    match_frame(gt, boxes, iou_threshold=0.50) if gt and boxes else {}
                )
                stats.update(
                    dict(
                        reference=len(labels),
                        predictions=len(boxes),
                        matched=len(pairs),
                    )
                )
                ov = overlap(boxes)
                for i, (stat, box) in labels.items():
                    refs.append((*stat, i in pairs))
                    if i not in pairs:
                        continue
                    tid = pairs[i]
                    u, t, w, h = boxes[tid]
                    l, g, x, y = box
                    bycal[token].append(
                        (
                            *stat,
                            tid,
                            (u + w) / 2,
                            (t + h) / 2,
                            w - u,
                            h - t,
                            (l + x) / 2,
                            (g + y) / 2,
                            ov[tid],
                        )
                    )
            counts.append(
                dict(site=site, sequence=seq, section=section, frames=len(rr), **stats)
            )
            head = "site seq frame obj kind X Y Z height occ trunc"
            for token, group in bycal.items():
                df = pd.DataFrame(
                    group, columns=(head + " tid u v w h gu gv overlap").split()
                )
                df["section"] = int(section)
                batches.append(geometry(df, params[token], planes[seq]["coef"]))
            print(k, stats["matched"], flush=True)
    df = pd.concat(batches, ignore_index=True)
    r = pd.DataFrame(refs, columns=(head + " matched").split())
    c = pd.DataFrame(counts)
    assert len(r) == c.reference.sum() and r.matched.sum() == c.matched.sum() == len(df)
    example = df[df.seq == "0058"]
    assert len(example) == 3200 and np.isclose(
        example.B.mean(), 2.1999894718, atol=1.0e-6
    )
    assert np.isclose(example.G.mean(), 3.5374301473, atol=1.0e-6)
    for name, value in [("paired", df), ("refs", r), ("sections", c)]:
        value.to_pickle(WORK / (name + ".pkl"))
    stamp = dict(
        front=sha(WORK / "front.json"),
        planes=sha(WORK / "planes.json"),
        labels_cal=dig.hexdigest(),
        design=sha(PLAN),
        issues=dict(issues),
        paired=len(df),
        valid=int(df.ok.sum()),
        diag=int(df.diag.sum()),
    )
    save(WORK / "pair.json", json.dumps(stamp, sort_keys=True).encode())
    print(stamp)
    print(c.groupby("site").sum(numeric_only=True))
    print(
        df.groupby("site")[
            ["G", "Z0", "B", "perpx", "det_size", "anchor_size", "surface_size"]
        ].mean()
    )


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
