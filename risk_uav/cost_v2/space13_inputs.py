"""Development-only reference consistency, camera matrices, and competing 2D boxes."""

from space1_geometry import cal, WORK, INF, ZipFile, PREFIX
from space2_cloud import manifest, anchor, align
from space3_motion import DEV, KEY, Path, sys, np, pd, read, save, norm, guard
from space7_opt import load


def box(v):
    return [float(v["2d_box"][k]) for k in ["xmin", "ymin", "xmax", "ymax"]]


def xyz(v):
    return [float(v["3d_location"][k]) for k in "xyz"]


def vehicles(z, r, key):
    assert r["intersection_loc"][-2:] in DEV
    a = [
        v
        for v in __import__("json").loads(z.read(INF + r[key]))
        if v["type"].lower() in ("car", "truck", "bus", "van")
    ]
    b = {int(v["track_id"]): v for v in a}
    assert len(b) == len(a)
    return b


def overlap(a, b):
    left = np.maximum(a[:, None, :2], b[None, :, :2])
    right = np.minimum(a[:, None, 2:], b[None, :, 2:])
    area = np.maximum(0, right - left).prod(-1)
    return area / np.maximum(
        1e-9,
        (a[:, 2:] - a[:, :2]).prod(1)[:, None]
        + (b[:, 2:] - b[:, :2]).prod(1)[None, :]
        - area,
    )


def collect(src, prior, risk, out):
    guard(out)
    groups, parts = manifest(src)
    orig = anchor(src, groups, parts)
    _, u = load(prior, risk)
    p = pd.read_pickle(WORK / "paired.pkl")
    d = u.merge(
        p[KEY + ["obj", "u", "v", "w", "h", "gu", "gv", "Y", "Z"]],
        on=KEY + ["obj"],
        validate="one_to_one",
    )
    assert len(d) == 58946
    indices = d.groupby(["seq", "frame"]).indices
    obs = d[["u", "v", "u", "v"]].to_numpy() + d[["w", "h", "w", "h"]].to_numpy() * [
        -0.5,
        -0.5,
        0.5,
        0.5,
    ]
    cat = []
    pairs = []
    mats = []
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for seq, frames in groups.items():
            site, part = parts[seq]
            assert site in DEV
            for r in frames:
                assert (
                    r["sequence_id"] == seq
                    and r["intersection_loc"] == "yizhuang" + site
                )
                frame = int(r["frame_id"])
                ts = int(r["image_timestamp"])
                dt = (ts - int(r["pointcloud_timestamp"])) / 1e6
                c = vehicles(z, r, "label_camera_std_path")
                l = vehicles(z, r, "label_lidar_std_path")
                K, R, t, A, b = cal(z, r)
                M, v = align(A, b, *orig[site])
                mat = [K, R, t, A, b, M, v, *orig[site]]
                mats.append([seq, frame, *np.concatenate([a.ravel() for a in mat])])
                for obj, item in c.items():
                    x = np.array(xyz(item))
                    loc = A @ x + b
                    dist = norm((A @ (x - xyz(l[obj])))[:2]) if obj in l else np.nan
                    cat.append(
                        (site, seq, frame, obj, ts, dt, dist, *loc[:2], *box(item))
                    )
                ix = indices.get((seq, frame))
                if ix is None:
                    continue
                ids = list(c)
                refs = np.array([box(c[i]) for i in ids])
                corners = np.array([xyz(c[i]) for i in ids]) @ A[:2].T + b[:2]
                iou = overlap(obs[ix], refs)
                for j, k in enumerate(ix):
                    obj = d.obj.iat[k]
                    a = ids.index(obj)
                    main = iou[j, a]
                    assert main >= 0.5 - 1e-7 and ts == d.stamp.iat[k]
                    assert (
                        abs(refs[a, [0, 2]].mean() - d.gu.iat[k]) < 1e-6
                        and abs(refs[a, [1, 3]].mean() - d.gv.iat[k]) < 1e-6
                    )
                    iou[j, a] = -1
                    alt = int(np.argmax(iou[j]))
                    pairs.append(
                        (
                            seq,
                            frame,
                            obj,
                            main,
                            max(0, iou[j, alt]),
                            ids[alt] if len(ids) > 1 else -1,
                            norm(corners[a] - corners[alt]) if len(ids) > 1 else np.nan,
                        )
                    )
    q = pd.DataFrame(
        cat,
        columns="site seq frame obj stamp lag lidar tx ty xmin ymin xmax ymax".split(),
    )
    assert len(q) == 72525 and len(pairs) == 58946 and len(mats) == 7480
    save(out / "reference.csv", q)
    save(
        out / "compete.csv",
        pd.DataFrame(pairs, columns="seq frame obj iou second alt gap".split()),
    )
    save(
        out / "matrix.csv",
        pd.DataFrame(
            mats,
            columns=["seq", "frame"] + ["c" + str(i) for i in range(len(mats[0]) - 2)],
        ),
    )
    print(len(q), q.lag.abs().max(), q.lidar.describe())


if __name__ == "__main__":
    collect(*map(Path, sys.argv[1:]))
