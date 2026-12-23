"""Fixed VisDrone split. Frame and reference extraction are separate operations."""

from argparse import ArgumentParser
from hashlib import file_digest
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import csv, json
from reliability_front import Source, process, TRAIN
from reliability_source import Checked as Original, extract, manifest, PIN
from separation import digest

CAMERAS = (126, 307, 289, 239, 352)
PUBLIC = Path(__file__).parent / "results/holdout"


def inventory(z):
    counts = Counter(
        Path(n).parent.name
        for n in z.namelist()
        if n.startswith(TRAIN + "/sequences/") and n.endswith(".jpg")
    )
    selected = {}
    for camera in CAMERAS:
        s = next(
            s
            for s in sorted(counts)
            if int(s.split("_")[0][3:]) == camera and 150 <= counts[s] <= 500
        )
        selected[s] = counts[s]
    return selected


def videos():
    with (PUBLIC / "members.csv").open(encoding="ascii") as f:
        v = {r["seq"]: int(r["frames"]) for r in csv.DictReader(f)}
    if tuple(int(s.split("_")[0][3:]) for s in v) != CAMERAS:
        raise ValueError("Holdout changed")
    return v


class Checked(Original):
    def __init__(self, base):
        super().__init__(base, manifest_path=PUBLIC / "members.csv", videos=videos())


def run(base, s, weights):
    if (
        digest(weights)
        != json.loads((PUBLIC / "model.json").read_text(encoding="ascii"))["weights"]
    ):
        raise ValueError("Detector changed")
    source = Source(base)
    process(base, source, s, weights, videos())
    (base / "front" / s / "original.sha256").write_text(
        source.raw.hexdigest(), encoding="ascii"
    )


if __name__ == "__main__":
    import sys

    if "--zip" in sys.argv:
        extract(videos())
    else:
        p = ArgumentParser()
        p.add_argument("--base", type=Path, required=True)
        p.add_argument("--weights", type=Path, required=True)
        a = p.parse_args()
        for s in videos():
            run(a.base, s, a.weights)
