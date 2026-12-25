"""Optional follow-up ONLY with official image-time references, after prediction freeze."""

from spd_project import sealed, calib, F, read, root, sys, np, pd, hashlib
from fixed_eval import match_frame
from spd_lidar import stats


def evaluate(n):
    rec, _, obs = sealed(n)
    paths = [F / r["label_camera_std_path"] for r in rec]
    missing = [p.name for p in paths if not p.is_file()]
    if missing:
        raise FileNotFoundError(
            f"Need all {n} official camera label files; missing {len(missing)}. No evaluation."
        )
    pairs = []
    labels = 0
    digest = hashlib.sha256()
    for i, (r, path) in enumerate(zip(rec, paths), 1):
        digest.update(path.read_bytes())
        ref = {}
        car = {}
        K, R, t, A, b = calib(r)
        for u in read(path):
            if u["type"].lower() not in {"car", "van", "bus", "truck"}:
                continue
            k = int(u["track_id"])
            if k in ref:
                raise ValueError("Duplicate reference ID")
            box = tuple(float(u["2d_box"][a]) for a in ("xmin", "ymin", "xmax", "ymax"))
            if not (box[2] > box[0] and box[3] > box[1]):
                raise ValueError("Invalid reference")
            ref[k] = box
            car[k] = np.array([float(u["3d_location"][a]) for a in "xyz"])
        labels += len(ref)
        pred = {z.raw_id: z for z in obs[obs.frame == i].itertuples()}
        boxes = {k: (v.x1, v.y1, v.x2, v.y2) for k, v in pred.items()}
        for k, j in match_frame(ref, boxes, iou_threshold=0.50).items():
            xyz = car[k]
            xy = (A @ xyz + b)[:2]
            z = pred[j]
            pairs.append(
                dict(
                    frame=i,
                    track=j,
                    vehicle=k,
                    ref_x=xy[0],
                    ref_y=xy[1],
                    forward=xyz[0],
                    bottom=np.linalg.norm(xy - [z.ground_x, z.ground_y]),
                    middle=np.linalg.norm(xy - [z.center_x, z.center_y]),
                )
            )
    if not pairs:
        raise ValueError("Zero 2D matches. Check label coordinates.")
    m = pd.DataFrame(pairs)
    scored = m[np.isfinite(m.bottom) & np.isfinite(m.middle)]
    rows = []
    for name, g in [
        ("all", scored),
        ("under30", scored[scored.forward < 30]),
        ("30to60", scored[(scored.forward >= 30) & (scored.forward < 60)]),
        ("60plus", scored[scored.forward >= 60]),
    ]:
        for k in ("bottom", "middle"):
            rows.append(
                dict(
                    group=name,
                    anchor=k,
                    all_labels=labels,
                    all_predictions=len(obs),
                    matched=len(m),
                    matched_unprojectable=len(m) - len(scored),
                    **stats(g[k]),
                )
            )
    m.to_csv(root(n) / "matches.csv", mode="x", index=False)
    pd.DataFrame(rows).to_csv(
        root(n) / "official.csv", mode="x", index=False, lineterminator="\n"
    )
    print(digest.hexdigest(), pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    evaluate(int(sys.argv[1]))
