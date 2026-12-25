"""Build a local-only reference audit for the 302 tail observations."""

from space3_motion import Path, read, sys, guard, HERE, json
from space1_front import WORK, HIST, catalog
import os


def build(src, out):
    guard(out)
    d = read(out / "support.csv").query("K>10").sort_values("K", ascending=False)
    rays = read(out / "rays.csv")
    d = d.merge(
        rays, on=["site", "seq", "section", "frame", "tid"], validate="one_to_one"
    )
    assert len(d) == 302
    frames = {}
    for section, rr in catalog(src).items():
        folder = (
            HIST / "frames/spd_yizhuang09"
            if section == "s09_0058_0"
            else WORK / "frames" / section
        )
        for j, r in enumerate(rr, 1):
            f = folder / ("img%06d.jpg" % j)
            assert f.is_file()
            frames[r["sequence_id"], int(r["frame_id"])] = Path(
                os.path.relpath(f.resolve(), out.resolve())
            ).as_posix()
    refs = read(out / "reference.csv").set_index(["seq", "obj", "frame"])
    rows = []
    for z in d.itertuples():
        arr = []
        for k in [-1, 0, 1]:
            key = (z.seq, z.obj, z.frame + k)
            box = None
            if key in refs.index:
                box = refs.loc[key, ["xmin", "ymin", "xmax", "ymax"]].round(3).tolist()
            arr.append([frames.get((z.seq, z.frame + k)), box])
        rows.append(
            [
                z.site,
                z.seq,
                z.frame,
                z.obj,
                arr,
                *[
                    round(float(x), 7)
                    for x in (
                        z.K,
                        z.Y_err,
                        z.before,
                        z.lu,
                        z.lv,
                        z.u,
                        z.v,
                        z.w,
                        z.h,
                        z.cross,
                        z.floor_gap,
                        z.a3,
                        z.l3,
                        z.ray_l,
                        z.turn,
                    )
                ],
                bool(z.mixed),
            ]
        )
    data = json.dumps(rows, ensure_ascii=False).replace("NaN", "null")
    text = (
        (HERE / "space13_view.html")
        .read_text(encoding="utf8")
        .replace("/*ROWS*/", data)
    )
    p = out / "index.html"
    if p.exists():
        assert p.read_text(encoding="utf8") == text
    else:
        p.write_text(text, encoding="utf8", newline="")


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
