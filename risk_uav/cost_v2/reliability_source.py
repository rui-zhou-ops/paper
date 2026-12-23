"""Recreate the local sample from the VisDrone2019-MOT training ZIP. No archive redistribution."""

from argparse import ArgumentParser
from pathlib import Path
from hashlib import file_digest
from zipfile import ZipFile
import csv, zlib
from reliability_front import VIDEOS, TRAIN, ROOT

PIN = "566d08fb53fff4e539f386f5a408ccf17854fd53814dc756bdede2de1dbb4014"
MANIFEST = Path(__file__).parent / "results/reliability/members.csv"


def manifest(z, path, videos=VIDEOS):
    with path.open("x", encoding="ascii", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["seq", "frames", "label_size", "label_crc"])
        for s, n in videos.items():
            x = z.getinfo(f"{TRAIN}/annotations/{s}.txt")
            w.writerow([s, n, x.file_size, x.CRC])


class Checked:
    def __init__(self, base, *, manifest_path=MANIFEST, videos=VIDEOS):
        self.base = base
        with manifest_path.open(encoding="ascii") as f:
            self.info = {r["seq"]: r for r in csv.DictReader(f)}
        if {s: int(v["frames"]) for s, v in self.info.items()} != videos:
            raise ValueError("Wrong sequences")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, path):
        key = Path(path).stem
        if path != f"{ROOT}/annotations/{key}.txt":
            raise ValueError("Wrong member")
        r = self.info[key]
        data = (
            self.base / "archive" / TRAIN / "annotations" / (key + ".txt")
        ).read_bytes()
        if len(data) != int(r["label_size"]) or zlib.crc32(data) != int(r["label_crc"]):
            raise ValueError("Reference changed")
        return data


def extract(videos=VIDEOS):
    p = ArgumentParser(description=__doc__)
    p.add_argument("--zip", type=Path, required=True)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--references", action="store_true")
    a = p.parse_args()
    with a.zip.open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != PIN:
            raise ValueError("Wrong file")
    with ZipFile(a.zip) as z:
        for s, n in videos.items():
            names = (
                [f"{TRAIN}/annotations/{s}.txt"]
                if a.references
                else [f"{TRAIN}/sequences/{s}/{t:07d}.jpg" for t in range(1, n + 1)]
            )
            for name in names:
                dest = a.base / "archive" / name
                dest.parent.mkdir(exist_ok=True, parents=True)
                with dest.open("xb") as f:
                    f.write(z.read(name))


if __name__ == "__main__":
    extract()
