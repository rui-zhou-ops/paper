"""Self-contained local explainer from public aggregate CSVs (no images or individual tracks)."""

import csv, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / "results/space1"


def data(n):
    with (P / (n + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write(dest):
    dest.mkdir(exist_ok=True, parents=True)
    values = {
        k: data(k)
        for k in [
            "metrics",
            "equal_weight",
            "radii",
            "grid",
            "geometry",
            "surface_check",
        ]
    }
    page = (ROOT / "space1_view.html").read_text(encoding="utf8")
    if (dest / "tracks.html").is_file():
        page = page.replace(
            "<!--TRACK_LINK-->",
            '<a href="tracks.html" style="color:#007167;text-decoration:none">逐车轨迹与误差曲线 ↗</a>',
        )
    (dest / "index.html").write_text(
        page.replace("/*DATA*/null", json.dumps(values, separators=(",", ":"))),
        encoding="utf8",
    )


if __name__ == "__main__":
    write(Path(sys.argv[1]))
