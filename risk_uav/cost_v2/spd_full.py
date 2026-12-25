"""Complete the predeclared 0058 prefix. Only aggregate outputs go in results/spd_0058."""

from collections import defaultdict
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from spd_project import (
    DATA,
    F,
    HERE,
    SEQ,
    info,
    sealed,
    root,
    read,
    calib,
    np,
    pd,
    sys,
    hashlib,
    json,
    sha,
)
from spd_inventory import PREFIX, INF, IMAGE, check

N = 251
OUT = HERE / "results/spd_0058"
BASE = root(N)
EX = PREFIX + "-Example/"
KEYS = (
    "calib_camera_intrinsic_path",
    "calib_virtuallidar_to_camera_path",
    "calib_virtuallidar_to_world_path",
)


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        with path.open("xb") as f:
            f.write(data)


def inputs(src):
    inventory = check(src)
    with ZipFile(src / (PREFIX + ".zip")) as meta, ZipFile(
        src / (PREFIX + "-Example.zip")
    ) as ex, ZipFile(src / (IMAGE + ".zip")) as all_images:
        data = ex.read(EX + "infrastructure-side/data_info.json")
        rr = json.loads(data)
        assert rr == [
            r
            for r in json.loads(meta.read(INF + "data_info.json"))
            if r["sequence_id"] == "0058"
        ]
        if (F / "data_info.json").exists():
            assert read(F / "data_info.json") == rr
        else:
            put(F / "data_info.json", data)
        rr, _ = info(N)
        road = "maps/yizhuang09.json"
        assert meta.read(PREFIX + "/" + road) == ex.read(EX + road)
        put(DATA / road, ex.read(EX + road))
        different = 0
        for r in rr:
            for key in KEYS:
                a = ex.read(EX + "infrastructure-side/" + r[key])
                assert a == meta.read(INF + r[key])
                put(F / r[key], a)
            jpg = ex.read(EX + "infrastructure-side/" + r["image_path"])
            different += int(
                jpg != all_images.read(IMAGE + "/" + Path(r["image_path"]).name)
            )
            put(F / r["image_path"], jpg)
        p = rr[0]["pointcloud_path"]
        put(F / p, ex.read(EX + "infrastructure-side/" + p))
    print(
        len(inventory),
        "sequences;",
        different,
        "image files differ in bytes. Using Example throughout.",
    )


def answers(src):
    # No labels required during inputs(), tracking or freezing.
    rec, _, _ = sealed(N)
    with ZipFile(src / (PREFIX + ".zip")) as meta, ZipFile(
        src / (PREFIX + "-Example.zip")
    ) as ex:
        for r in rec:
            key = r["label_camera_std_path"]
            data = meta.read(INF + key)
            assert data == ex.read(EX + "infrastructure-side/" + key)
            put(F / key, data)
    from spd_labels import evaluate

    if not (BASE / "official.csv").exists():
        evaluate(N)


def references(rec):
    rows = []
    dig = hashlib.sha256()
    for f, r in enumerate(rec, 1):
        path = F / r["label_camera_std_path"]
        dig.update(path.read_bytes())
        *_, A, b = calib(r)
        for u in read(path):
            if u["type"].lower() not in {"van", "bus", "car", "truck"}:
                continue
            xyz = np.array([float(u["3d_location"][k]) for k in "xyz"])
            box = [float(u["2d_box"][a]) for a in ("xmin", "ymin", "xmax", "ymax")]
            rows.append(
                (f, int(u["track_id"]), u["type"], *box, xyz[0], *(A @ xyz + b)[:2])
            )
    ref = pd.DataFrame(
        rows,
        columns="frame vehicle category left top right bottom forward ref_x ref_y".split(),
    )
    assert not ref.duplicated(["frame", "vehicle"]).any()
    return ref, dig.hexdigest()


def summary():
    import fixed_eval
    from proximal_freeze import read_locked

    rec, ts, obs = sealed(N)
    ref, digest = references(rec)
    match = pd.read_csv(BASE / "matches.csv")
    assert not match.duplicated(["frame", "track"]).any()
    gt = defaultdict(dict)
    for r in ref.itertuples():
        gt[r.frame][r.vehicle] = tuple(
            x / 2 for x in (r.left, r.top, r.right, r.bottom)
        )
    t, p = [read_locked(BASE / k, BASE / k) for k in ("locked", "pred")]
    roster = next(t["roster"].itertuples())
    assert roster.seq == SEQ
    with patch.object(fixed_eval, "BASE", BASE), patch.object(
        fixed_eval, "reference", return_value=gt
    ):
        counts, links = fixed_eval.evaluate(roster, p, fixed_eval.decisions(t, p), 0)
    assert counts["gt_boxes"] == len(ref) and counts["matched"] == len(match)
    assert counts["roi_boxes"] == len(obs)
    # Verify every exported distance against both the sealed predictions and reference data.
    mm = match.merge(
        obs,
        left_on=["frame", "track"],
        right_on=["frame", "raw_id"],
        validate="one_to_one",
    )
    a = mm.merge(
        ref, on=["frame", "vehicle"], suffixes=("", "_gt"), validate="one_to_one"
    )
    assert (
        len(a) == len(match)
        and np.allclose(a.ref_x, a.ref_x_gt)
        and np.allclose(a.ref_y, a.ref_y_gt)
    )
    assert np.allclose(a.forward, a.forward_gt)
    for name, key in [("ground", "bottom"), ("center", "middle")]:
        assert np.allclose(
            np.hypot(a[name + "_x"] - a.ref_x_gt, a[name + "_y"] - a.ref_y_gt),
            a[key],
            atol=1e-7,
        )
    assert np.isfinite(a[["bottom", "middle"]]).all().all()
    get = pd.read_csv(BASE / "official.csv")
    for s in get.itertuples():
        assert (
            s.all_labels,
            s.all_predictions,
            s.matched,
            s.matched_unprojectable,
        ) == (len(ref), len(obs), len(match), 0)
        sub = {
            "all": lambda d: d,
            "under30": lambda d: d[d.forward < 30],
            "30to60": lambda d: d[(d.forward >= 30) & (d.forward < 60)],
            "60plus": lambda d: d[d.forward >= 60],
        }[s.group]
        v = sub(mm)[s.anchor]
        assert (
            len(v) == s.n
            and np.isclose(v.mean(), s.mean)
            and np.isclose(v.median(), s.median)
        )
        assert np.isclose(v.quantile(0.9), s.p90) and (v <= 2).sum() == s.within2
        get.loc[get.group == s.group, "group_labels"] = len(sub(ref))
    get["group_labels"] = get.group_labels.astype(int)
    get["within2_matched"] = get.within2 / get.n
    get["within2_all_ref"] = get.within2 / get.group_labels
    observed = ref.merge(
        mm.drop(columns=["ref_x", "ref_y", "forward"]).rename(
            columns={"bottom": "err_ground", "middle": "err_center"}
        ),
        how="left",
        on=["frame", "vehicle"],
        validate="one_to_one",
    )
    cars = []
    for k, g in observed.groupby("vehicle"):
        ids = g.net_id.dropna()
        major = int(ids.value_counts().max()) if len(ids) else 0
        cars.append(
            dict(
                vehicle=k,
                frames=len(g),
                paired=len(ids),
                different_ids=ids.nunique(),
                major_hits=major,
                full=bool(major == len(g) and g.frame.diff().dropna().eq(1).all()),
                first=int(g.frame.min()),
                last=int(g.frame.max()),
                span_m=float(
                    np.linalg.norm(
                        g[["ref_x", "ref_y"]].values[-1]
                        - g[["ref_x", "ref_y"]].values[0]
                    )
                ),
                median_ground=g.err_ground.median() if len(ids) else None,
                median_center=g.err_center.median() if len(ids) else None,
            )
        )
    cars = pd.DataFrame(cars)
    assert (
        int((5 * cars.major_hits >= 4 * cars.frames).sum()) == counts["net_one_id_80"]
    )
    counts.update(
        full_same_id=int(cars.full.sum()),
        multiple_ids=int((cars.different_ids > 1).sum()),
        full_moving35=int((cars.full & (cars.span_m >= 35)).sum()),
        moving35=int((cars.span_m >= 35).sum()),
        improved=int((mm.middle < mm.bottom).sum()),
        over10=int((mm.middle > 10).sum()),
        over10_far=int(((mm.middle > 10) & (mm.forward >= 60)).sum()),
        elapsed_s=ts[-1],
        max_gap_s=np.diff(ts).max(),
        min_gap_s=np.diff(ts).min(),
    )
    OUT.mkdir(exist_ok=True)
    for data, name in [
        (pd.DataFrame([counts]), "counts"),
        (pd.DataFrame(links), "links"),
        (get, "errors"),
    ]:
        print(data.to_string(index=False))
        put(
            OUT / (name + ".csv"),
            data.to_csv(
                index=False, float_format="%.10g", lineterminator="\n"
            ).encode(),
        )
    receipt = read(BASE / "receipt.json")
    receipt["label_sha256"] = digest
    receipt["pairs_sha256"] = sha(BASE / "matches.csv")
    put(OUT / "receipt.json", (json.dumps(receipt, indent=2) + "\n").encode())
    for data, name in [(observed, "observations"), (cars, "vehicles")]:
        put(
            BASE / (name + ".csv"),
            data.to_csv(
                index=False, float_format="%.12g", lineterminator="\n"
            ).encode(),
        )


if __name__ == "__main__":
    if sys.argv[1] == "inputs":
        inputs(Path(sys.argv[2]))
    elif sys.argv[1] == "score":
        answers(Path(sys.argv[2]))
        summary()
    else:
        raise ValueError("inputs or score, followed by archive directory")
