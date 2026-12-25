"""Offline private export. First score every prediction, then verify against the cached pairing."""

from space2_fit import (
    WORK,
    OLD,
    DEV,
    KEY,
    VARIANTS,
    FEATURES,
    predict,
    radius,
    joblib,
    pd,
    np,
    json,
    Path,
    sys,
    threadpool_limits,
    sha,
)
from space2_extra import blend
from space1_front import HERE, save


def read(path, name):
    return pd.read_csv(path / name, dtype={"seq": str, "site": str})


def save_table(path, t):
    save(
        path, t.to_csv(index=False, float_format="%.12g", lineterminator="\n").encode()
    )


def score(first, out):
    assert HERE.parents[1] not in [out.resolve(), *out.resolve().parents]
    assert first.resolve() != out.resolve()
    info = json.loads((WORK / "fit.json").read_bytes())
    rec = json.loads((WORK / "features.json").read_bytes())
    assert info["features"] == sha(WORK / "features.json")
    orig = read(first, "development_positions.csv")
    assert len(orig) == 70232 and set(orig.site) == set(DEV)
    d = orig[KEY + ["u", "v", "w", "h", "hx", "hy"]].rename(
        columns=dict(hx="H_x", hy="H_y")
    )
    dist = np.hypot(orig.bx - orig.hx, orig.by - orig.hy)
    assert np.isfinite(dist).all()
    # Rebuild the original coarse distances from the original projection's
    # per-frame camera centres, without any reference positions.
    centers = pd.read_pickle(WORK / "origins.pkl")
    d = d.merge(centers, on=["seq", "frame"], how="left", validate="many_to_one")
    assert d[KEY].equals(orig[KEY])
    d["H_dist"] = np.hypot(orig.bx - d.cx, orig.by - d.cy)
    d = d.drop(columns=["cx", "cy"])
    for role in VARIANTS:
        p = WORK / f"input_{role}.pkl"
        assert sha(p) == rec["files"][role]
        t = orig[KEY].merge(
            pd.read_pickle(p), on=KEY, how="left", validate="one_to_one"
        )
        assert t[KEY].equals(orig[KEY]) and t.notna().all().all()
        if role == "S":
            for field in ["part", "direct", "dz_surface", "local_mass"]:
                d[field] = t[field]
            d["S_dist"] = t.dist
        for site in DEV:
            g = t[t.site == site]
            key = role + "_" + site
            assert set(info["folds"][key]["train"]) == set(DEV) - {site}
            models = joblib.load(WORK / (key + ".joblib"))
            delta = predict(models["m"], g, FEATURES)
            for k in "xy":
                d.loc[g.index, role + "_" + k] = g["b" + k] + g["d" + k] * delta
            if role == "S":
                for method, q in [
                    ("H", orig.loc[g.index, "r90"]),
                    ("S", models["q"].predict(g[FEATURES].astype(float))),
                ]:
                    table = radius(
                        q,
                        d.loc[g.index, method + "_dist"],
                        info["folds"][method + "_" + site]["calibration"],
                    )
                    for j in range(4):
                        d.loc[g.index, method + "_Q" + str(j)] = table[:, j]
    d = blend(d)
    assert d.notna().all().all()
    save_table(out / "positions.csv", d)
    return d


def origins(src):
    from space2_cloud import manifest, ZipFile, PREFIX
    from space1_geometry import cal

    rows = []
    groups, _ = manifest(src)
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for seq, rr in groups.items():
            for r in rr:
                K, R, t, A, b = cal(z, r)
                cx, cy = (b - A @ np.linalg.solve(R, t))[:2]
                rows.append((seq, int(r["frame_id"]), cx, cy))
    pd.DataFrame(rows, columns=["seq", "frame", "cx", "cy"]).to_pickle(
        WORK / "origins.pkl"
    )


def verify(d, first, out):
    ref = read(first, "development_reference_check.csv")
    kept = [
        "site",
        "seq",
        "frame",
        "obj",
        "kind",
        "X",
        "tx",
        "ty",
        "matched",
        "section",
        "tid",
    ]
    u = ref[kept].merge(
        d.drop(columns=["u", "v", "h", "w"]), on=KEY, how="left", validate="many_to_one"
    )
    assert (
        len(u) == 72525
        and (u.matched == u.H_x.notna()).all()
        and u.matched.sum() == 58946
    )
    for m in ["H", "A", "P", "S", "R", "F", "M"]:
        u[m] = np.hypot(u[m + "_x"] - u.tx, u[m + "_y"] - u.ty)
    q = pd.read_pickle(WORK / "extra.pkl")
    inputs = [m for m in d if "_Q" in m] + [
        "H",
        "A",
        "P",
        "S",
        "R",
        "F",
        "M",
        "H_dist",
        "S_dist",
    ]
    check = q[KEY].merge(u[u.matched], on=KEY, how="left", validate="one_to_one")
    err = (check[inputs] - q[inputs]).abs()
    assert err.notna().all().all() and err.max().max() < 1e-5
    print(
        "All predictions, references, checked pairs, largest absolute difference:",
        len(d),
        len(u),
        len(check),
        err.max().max(),
    )
    save_table(out / "observations.csv", u)
    return u


def page(u, out):
    template = (HERE / "space1_tracks.html").read_text(encoding="utf8")
    for method, title, rad in [
        ("S", "预定曲面 S", "S_Q3"),
        ("R", "事后融合 R", "R_Q3"),
    ]:
        arr = []
        for (site, seq, obj), g in u.groupby(["site", "seq", "obj"]):
            fields = "frame tx ty X section tid H_x H_y".split() + [
                method + "_x",
                method + "_y",
                "H",
                method,
                rad,
                "influence",
            ]
            arr.append(
                [
                    site,
                    seq,
                    int(obj),
                    str(g.kind.mode().iloc[0]),
                    json.loads(
                        g.sort_values("frame")[fields].to_json(
                            orient="values", double_precision=5
                        )
                    ),
                ]
            )
        assert len(arr) == 1179
        x = (
            template.replace("原固定高度", "第一阶段 H")
            .replace("自适应校正", title)
            .replace("逐车核查", "第二阶段 · " + title)
        )
        x = x.replace("同一辆车的定位偏差如何变化？", title + " 与原方法的定位偏差")
        x = x.replace(
            "误差半径只供诊断，全体配对实际覆盖率 84.40%。",
            (
                "图中显示分距离校准 Q3 的经验半径。"
                if method == "S"
                else "校正后半径为原 H 的 Q3 半径加坐标位移。融合权重为 0 时沿用原位置。"
            ),
        )
        if method == "R":
            x = x.replace(
                "'　跟踪编号 '+p[5]",
                "'　编号 '+p[5]+'　曲面权重 '+(100*p[13]).toFixed(0)+'%'",
            )
        other = "R" if method == "S" else "S"
        x = x.replace(
            '<a href="index.html">',
            '<a href="tracks_'
            + other
            + '.html">切换至'
            + ("事后融合 R" if other == "R" else "预定曲面 S")
            + '</a><a href="index.html">',
        )
        x = x.replace(
            "/*TRACKS*/null", json.dumps(arr, allow_nan=False, separators=(",", ":"))
        )
        (out / ("tracks_" + method + ".html")).write_text(x, encoding="utf8")


if __name__ == "__main__":
    with threadpool_limits(1):
        src, first, out = map(Path, sys.argv[1:])
        origins(src)
        d = score(first, out)
        page(verify(d, first, out), out)
