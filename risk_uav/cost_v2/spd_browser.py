"""Local single-file viewer. Never commit the HTML output containing camera imagery and IDs."""

import base64
from pathlib import Path
from spd_full import BASE, OUT, N, put
from spd_project import np, pd, read, sealed, DATA, F, cv2, calib, sys, json
from spd_replay import vectors


def build(dest):
    dest = dest.resolve()
    if OUT.parents[3] in dest.parents or dest == OUT.parents[3]:
        raise ValueError("Choose an output directory outside the Git repository.")
    dest.mkdir(exist_ok=True, parents=True)
    rec, ts, _ = sealed(N)
    xyz = pd.read_csv(BASE / "observations.csv")
    stats = pd.read_csv(BASE / "vehicles.csv").sort_values("span_m", ascending=False)
    _, _, _, A, b = calib(rec[0])
    v = A[:2, 0] / np.linalg.norm(A[:2, 0])
    axes = np.array([[v[1], -v[0]], v])

    def local(q):
        return ((q - b[:2]) @ axes.T).round(3)

    for mode in ("ref", "ground", "center"):
        key = [mode + "_x", mode + "_y"]
        xyz[key] = local(xyz[key].to_numpy())
    atlas = read(DATA / "maps/yizhuang09.json")

    def visible(p):
        return (
            len(p) > 1
            and np.all(p.max(0) > [-100, -65])
            and np.all(p.min(0) < [110, 260])
        )

    lanes = []
    for r in atlas["LANE"].values():
        if not r["left_boundary"] or not r["right_boundary"]:
            continue
        a, c = [local(vectors(r[k])) for k in ("left_boundary", "right_boundary")]
        if len(a) < 2 or len(c) < 2 or not visible(np.vstack([a, c])):
            continue
        lanes.append(
            [
                a.tolist(),
                c.tolist(),
                int(bool(r["is_intersection"])),
                int(r["lane_type"] == "CITY_DRIVING"),
            ]
        )

    def polygons(name):
        for r in atlas[name].values():
            if len(r["polygon"]) < 3:
                continue
            p = local(vectors(r["polygon"]))
            if visible(p):
                yield p.tolist()

    fields = "frame ref_x ref_y ground_x ground_y center_x center_y net_id err_ground err_center left top right bottom x1 y1 x2 y2".split()
    cars = []
    for z in stats.itertuples():
        g = xyz[xyz.vehicle == z.vehicle]
        cars.append(
            dict(
                id=z.vehicle,
                kind=g.category.iloc[0],
                n=z.frames,
                hits=z.paired,
                ids=z.different_ids,
                span=round(z.span_m, 1),
                a=json.loads(g[fields].to_json(orient="values", double_precision=4)),
            )
        )
    imgs = []
    for r in rec:
        im = cv2.imdecode(np.fromfile(F / r["image_path"], np.uint8), 1)
        frame = cv2.resize(im, (1152, 648), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 88])
        assert ok
        imgs.append(base64.b64encode(buf).decode("ascii"))
    data = dict(
        ts=ts.tolist(),
        lanes=lanes,
        walks=list(polygons("CROSSWALK")),
        junctions=list(polygons("JUNCTION")),
        cars=cars,
        img=imgs,
    )
    template = Path(__file__).with_name("spd_browser.html").read_text(encoding="utf8")
    html = template.replace(
        "/*PAYLOAD*/null",
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
    )
    put(dest / "index.html", html.encode("utf8"))
    for name in ("observations.csv", "vehicles.csv"):
        put(dest / name, (BASE / name).read_bytes())
    for name in ("errors.csv", "counts.csv", "links.csv"):
        put(dest / name, (OUT / name).read_bytes())
    print(len(imgs), "frames", len(cars), "vehicles", len(html), "chars")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
