"""Offline summary; private map support is embedded only on explicit local export."""

import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    with (HERE / "results/space2" / (name + ".csv")).open(
        encoding="utf8", newline=""
    ) as f:
        return list(csv.DictReader(f))


def build(dest, local):
    dest.mkdir(parents=True, exist_ok=True)
    data = {
        k: read(k)
        for k in [
            "position",
            "fallback",
            "uncertainty",
            "containment",
            "map",
            "terrain",
            "support",
        ]
    }
    data["links"] = all(
        (dest / ("tracks_" + r + ".html")).is_file() for r in ["S", "R"]
    )
    if local:
        assert HERE.parents[1] not in [dest.resolve(), *dest.resolve().parents]
        import pandas as pd
        import hashlib

        WORK = HERE.parents[1] / "private_review/space2"
        rec = json.loads((WORK / "maps.json").read_bytes())
        maps = {}
        for t in data["map"]:
            k = t["site"] + "_" + t["map_part"]
            p = WORK / ("tiles_" + k + ".pkl")
            assert hashlib.sha256(p.read_bytes()).hexdigest() == rec["files"][p.name]
            g = pd.read_pickle(p)
            maps[k] = json.loads(
                g[g.use][["x", "y", "offset", "frames"]].to_json(
                    orient="values", double_precision=5
                )
            )
        data["cells"] = maps
    page = (
        (HERE / "space2_view.html")
        .read_text(encoding="utf8")
        .replace(
            "/*DATA*/null", json.dumps(data, allow_nan=False, separators=(",", ":"))
        )
    )
    (dest / "index.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    build(Path(sys.argv[1]), "--local" in sys.argv[2:])
