"""Build the offline crossing index. The embedded per-car records stay local."""

from pathlib import Path
import json, sys
from lumpi_project import B, pd


def write_view(dest):
    dest.mkdir(parents=True, exist_ok=True)
    v = pd.read_csv(B / "vehicles.csv")
    v = v[v.crossing].copy()
    v["share"] = v.net_hits / v.frames
    v = v.sort_values(["share", "extent", "gid"], ascending=[False, False, True])
    ref = pd.read_csv(B / "reference_and_errors.csv")
    by = ref.groupby("gid")
    data = []
    for row in v.itertuples():
        t = by.get_group(row.gid)
        cols = (
            "gx gy ground_x ground_y center_x center_y ground_m center_m net_id".split()
        )
        data.append(
            dict(
                id=row.gid,
                start=row.start - 1,
                k=row.net_dominant,
                hits=row.net_hits,
                span=round(row.extent, 1),
                matched=row.matched,
                a=json.loads(t[cols].to_json(orient="values", double_precision=3)),
            )
        )
    text = (Path(__file__).with_name("lumpi_view.html")).read_text(encoding="utf8")
    (dest / "index.html").write_text(
        text.replace(
            "/*RECORDS*/[]", json.dumps(data, separators=(",", ":"), allow_nan=False)
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    write_view(Path(sys.argv[1]))
