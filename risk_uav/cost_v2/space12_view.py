"""Create a local offline review page. No image or individual record enters the git tree."""

import os
from space3_motion import HERE, DEV, KEY, guard, hashed, read, pd, np, sys, json, Path
from space1_front import WORK, HIST, catalog

METHODS = "R K Y T H J Jm KB D A W Wbox Wdirect".split()
P = HERE / "results"


def rowdata(a):
    return (
        a.replace([np.inf, -np.inf], np.nan)
        .astype(object)
        .where(a.notna(), None)
        .values.tolist()
    )


def run(src, ten, six, out):
    guard(out)
    assert (
        hashed(ten / "positions.csv")
        == json.loads((P / "space10/solver.json").read_bytes())["positions"]
    )
    assert (
        hashed(six / "radii.csv")
        == json.loads((P / "space6/radius.json").read_bytes())["predictions"]
    )
    q = read(ten / "observations.csv")
    # Nullable timestamps in the scored CSV were rounded by the 15-digit
    # exporter. Use exact integer solver timestamps and original image times.
    raw = read(ten / "positions.csv", usecols=KEY + ["stamp"])
    q = q.rename(columns={"stamp": "display_stamp"}).merge(
        raw, on=KEY, how="left", validate="many_to_one"
    )
    assert (q.display_stamp - q.stamp).abs().max() <= 5
    assert len(q) == 72525 and q.matched.sum() == 58946 and set(q.site) == set(DEV)
    z = pd.read_pickle(WORK / "paired.pkl")[KEY + ["obj", "u", "v", "w", "h"]]
    q = q.merge(z, how="left", on=KEY + ["obj"], validate="one_to_one")
    u = read(six / "radii.csv", usecols=KEY + ["K_E3"])
    q = q.merge(u, on=KEY, how="left", validate="many_to_one")
    assert q.matched.equals(q.u.notna()) and q.matched.equals(q.K_E3.notna())
    info = []
    paths = []
    for section, rr in catalog(src).items():
        site, seq, i = section[1:].split("_")
        assert site in DEV
        folder = (
            HIST / "frames/spd_yizhuang09"
            if section == "s09_0058_0"
            else WORK / "frames" / section
        )
        paths.append(
            os.path.relpath(folder.resolve(), out.resolve()).replace(os.sep, "/")
        )
        for j, r in enumerate(rr, 1):
            assert (folder / ("img%06d.jpg" % j)).is_file()
            info.append(
                [
                    site,
                    seq,
                    int(r["frame_id"]),
                    int(r["image_timestamp"]),
                    len(paths) - 1,
                    j,
                ]
            )
    f = pd.DataFrame(info, columns=["site", "seq", "frame", "time", "folder", "image"])
    assert len(f) == 7480
    q = q.merge(f, how="left", on=["site", "seq", "frame"], validate="many_to_one")
    assert (
        q.time.notna().all()
        and (q.loc[q.matched, "stamp"] == q.loc[q.matched, "time"]).all()
    )
    q["time"] = (q.time - q.groupby("seq").time.transform("min")) / 1e6
    q = q.sort_values(["site", "seq", "obj", "frame"])
    cols = "frame time folder image X tx ty path u v w h K_E3".split() + [
        m + "_" + c for m in METHODS for c in "xy"
    ]
    q[cols[4:]] = q[cols[4:]].round(3)
    tracks = []
    for (s, k, i), g in q.groupby(["site", "seq", "obj"]):
        tracks.append(
            [s, k, int(i), g.kind.iloc[0], int(g.matched.sum()), rowdata(g[cols])]
        )
    assert len(tracks) == 1179
    a = read(P / "space10/position.csv")
    a = a[a.method.isin(METHODS) & a.band.isin(["all", "120+", "90+"])]
    for (m, b), g in a.groupby(["method", "band"]):
        x = q if b == "all" else q[q.X >= (120 if b == "120+" else 90)]
        r = g[g.site == "all"].iloc[0]
        assert x[m].gt(10).sum() == r.over and abs(x[m].mean() - r["mean"]) < 1e-7
    obj = dict(tracks=tracks, methods=METHODS, paths=paths, stats=a.to_dict("records"))
    template = (HERE / "space12_view.html").read_text(encoding="utf8")
    val = template.replace(
        "/*EMBED*/null",
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
    )
    p = out / "index.html"
    if p.exists() and p.read_text(encoding="utf8") != val:
        raise FileExistsError(p)
    p.write_text(val, encoding="utf8", newline="\n")
    print("Local page generated", len(tracks), len(val), len(paths))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
