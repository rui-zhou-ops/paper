"""Local review only. Group by reference ID, without filling gaps or relinking predictions."""

from space1_front import (
    HERE,
    WORK,
    DEV,
    catalog,
    ZipFile,
    INF,
    PREFIX,
    Path,
    json,
    sys,
    save,
)
from space1_geometry import cal, pd, np


def displacement(tab):
    # Same post-hoc reference endpoint distance as the earlier 0058 diagnosis.
    from space1_summary import write

    g = tab.sort_values("frame").groupby(["site", "seq", "obj"])
    a = g.agg(
        sx=("tx", "first"),
        sy=("ty", "first"),
        ex=("tx", "last"),
        ey=("ty", "last"),
        frames=("frame", "size"),
        n=("B", "count"),
        B=("B", "mean"),
        H=("H", "mean"),
    )
    a["long"] = np.hypot(a.ex - a.sx, a.ey - a.sy) >= 35.0
    rows = []
    for site, b in [("all", a)] + list(a.groupby(level="site")):
        for flag, h in b.groupby("long"):
            rows.append(
                dict(
                    site=site,
                    displacement="ge35" if flag else "lt35",
                    tracks=len(h),
                    paired_tracks=h.B.count(),
                    refs=h.frames.sum(),
                    n=h.n.sum(),
                    B_track=h.B.mean(),
                    H_track=h.H.mean(),
                    improved=(h.H < h.B).sum(),
                    B_pair=(h.B * h.n).sum() / h.n.sum(),
                    H_pair=(h.H * h.n).sum() / h.n.sum(),
                )
            )
    write(rows, "displacement")


def export(src, folder):
    assert HERE.parents[1] not in [folder.resolve(), *folder.resolve().parents]
    refs = pd.read_pickle(WORK / "refs.pkl").copy()
    folds = pd.read_pickle(WORK / "cv.pkl")
    keys = ["site", "seq", "frame", "obj"]
    assert set(refs.site) == set(folds.site) == set(DEV)
    pred = pd.read_csv(
        folder / "development_positions.csv", dtype={"seq": str, "site": str}
    )
    it = ["site", "seq", "frame", "section", "tid"]
    valid = folds[keys + ["section", "tid", "B", "H"]].merge(
        pred[it + ["hx", "hy", "bx", "by", "r90"]],
        on=it,
        validate="one_to_one",
        how="left",
    )
    parts = []
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for k, rows in catalog(src).items():
            site, seq, s = k[1:].split("_")
            assert site in DEV
            groups = {}
            for row in rows:
                token = z.getinfo(INF + row["calib_virtuallidar_to_world_path"]).CRC
                groups.setdefault(token, []).append(row)
            for rr in groups.values():
                *_, A, b = cal(z, rr[0])
                q = refs[
                    (refs.seq == seq)
                    & refs.frame.isin([int(r["frame_id"]) for r in rr])
                ].copy()
                q["tx"], q["ty"] = (q[["X", "Y", "Z"]].to_numpy() @ A[:2].T + b[:2]).T
                parts.append(q)
    tab = (
        pd.concat(parts)
        .merge(valid, on=keys, how="left", validate="one_to_one")
        .sort_values(keys)
    )
    assert len(tab) == len(refs) and tab.matched.sum() == len(folds)
    q = tab[tab.matched]
    for field in ["B", "H"]:
        assert (
            np.max(
                abs(
                    np.hypot(
                        q[field.lower() + "x"] - q.tx, q[field.lower() + "y"] - q.ty
                    )
                    - q[field]
                )
            )
            < 1.0e-5
        )
    csv = tab[
        "site seq frame obj kind X tx ty matched section tid bx by hx hy B H r90".split()
    ]
    save(
        folder / "development_reference_check.csv",
        csv.to_csv(index=False, lineterminator="\n", float_format="%.12g").encode(),
    )
    data = []
    for (site, seq, obj), t in tab.groupby(["site", "seq", "obj"]):
        t = t.sort_values("frame")
        names = "frame tx ty X section tid bx by hx hy B H r90".split()
        data.append(
            [
                site,
                seq,
                int(obj),
                str(t.kind.mode().iloc[0]),
                json.loads(t[names].to_json(orient="values", double_precision=4)),
            ]
        )
    assert len(data) == 1179
    displacement(tab)
    page = (HERE / "space1_tracks.html").read_text(encoding="utf8")
    (folder / "tracks.html").write_text(
        page.replace(
            "/*TRACKS*/null", json.dumps(data, allow_nan=False, separators=(",", ":"))
        ),
        encoding="utf8",
    )
    print(len(tab), len(q), len(data))


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
