"""Independent longer VisDrone videos. Frames and reference files extracted separately."""

from argparse import ArgumentParser
from pathlib import Path
from collections import Counter
import csv, json
import numpy as np
from reliability_front import Source, process, TRAIN
from reliability_source import Checked as Original, extract
from holdout_model import PUBLIC as MODEL, digest

PUBLIC = Path(__file__).parent / "results/expanded"
OLD = {
    86,
    117,
    137,
    182,
    268,
    305,
    339,
    76,
    361,
    124,
    150,
    366,
    363,
    295,
    145,
    222,
    329,
    140,
    342,
    323,
    308,
    72,
    218,
    13,
    71,
    138,
    79,
    360,
    326,
    309,
    143,
    126,
    307,
    289,
    239,
    352,
}
CAMERAS = (264, 248, 300, 270, 263, 357, 244, 20)


def select_archive(z):
    counts = Counter(
        Path(n).parent.name
        for n in z.namelist()
        if n.startswith(TRAIN + "/sequences/") and n.endswith(".jpg")
    )
    remaining = {}
    for s, n in sorted(counts.items()):
        camera = int(s[3:10])
        if camera not in OLD and 501 <= n <= 800:
            remaining.setdefault(camera, s)
    names = np.random.default_rng(2501).permutation(list(remaining.values()))[:8]
    if tuple(int(s[3:10]) for s in names) != CAMERAS:
        raise ValueError("Unexpected archive")
    return {str(s): counts[s] for s in names}


def videos():
    with (PUBLIC / "members.csv").open(encoding="ascii") as f:
        v = {r["seq"]: int(r["frames"]) for r in csv.DictReader(f)}
    if tuple(int(s[3:10]) for s in v) != CAMERAS or sum(v.values()) != 5167:
        raise ValueError("Changed split")
    return v


class Checked(Original):
    def __init__(self, base):
        super().__init__(base, manifest_path=PUBLIC / "members.csv", videos=videos())


def run(base, s, weights):
    if (
        digest(weights)
        != json.loads((MODEL / "model.json").read_text(encoding="ascii"))["weights"]
    ):
        raise ValueError("Changed weights")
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
        parser = ArgumentParser(description=__doc__)
        parser.add_argument("--base", required=True, type=Path)
        parser.add_argument("--weights", required=True, type=Path)
        args = parser.parse_args()
        for s in videos():
            run(args.base, s, args.weights)
