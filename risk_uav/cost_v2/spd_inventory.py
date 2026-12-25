"""Check the four SPD roadside archives without viewing vehicle answers or unpacking them.
Use a split-ZIP-aware tool to test compressed streams separately.
"""

import csv
import json
from collections import defaultdict, Counter
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

PREFIX = "V2X-Seq-SPD"
INF = PREFIX + "/infrastructure-side/"
LIDAR = PREFIX + "-infrastructure-side-velodyne"
IMAGE = PREFIX + "-infrastructure-side-image"


def split_names(directory):
    # The supplied two-part archive has its complete central directory on disk 1.
    # No archive member contents are needed for inventory.
    volumes = [directory / (LIDAR + ext) for ext in (".z01", ".zip")]
    sizes = [v.stat().st_size for v in volumes]
    with volumes[-1].open("rb") as f:
        f.seek(-22, 2)
        sig, disk, start, entries, n, length, offset, comment = struct.unpack(
            "<4s4H2LH", f.read(22)
        )
        assert sig == b"PK\x05\x06" and disk == start == 1 and entries == n
        assert comment == 0 and offset + length == f.tell() - 22 - 76
        f.seek(offset + length)
        assert f.read(4) == b"PK\x06\x06"  # ZIP64 end record
        f.seek(-42, 2)
        assert f.read(4) == b"PK\x06\x07"  # ZIP64 locator
        f.seek(offset)
        for _ in range(n):
            h = struct.unpack("<4s6H3L5H2L", f.read(46))
            assert h[0] == b"PK\x01\x02" and h[13] in (0, 1) and h[16] < sizes[h[13]]
            name = f.read(h[10]).decode()
            f.seek(h[11] + h[12], 1)
            if name.endswith(".pcd"):
                assert h[9] > 0 and name.startswith(LIDAR + "/")
                yield name.split("/")[-1]
        assert f.tell() == offset + length


def check(directory):
    if not __debug__:
        raise RuntimeError("Run without -O")
    with ZipFile(directory / (PREFIX + ".zip")) as m, ZipFile(
        directory / (IMAGE + ".zip")
    ) as z:
        rows = json.loads(m.read(INF + "data_info.json"))
        names = Counter(i.filename for i in m.infolist() if i.file_size)
        images = [
            i.filename
            for i in z.infolist()
            if i.file_size and i.filename.endswith(".jpg")
        ]
        assert len(rows) == len({r["frame_id"] for r in rows})
        expected = [IMAGE + "/" + Path(r["image_path"]).name for r in rows]
        assert Counter(expected) == Counter(images)
        assert Counter(split_names(directory)) == Counter(
            Path(r["pointcloud_path"]).name for r in rows
        )
        scenes = defaultdict(list)
        for r in rows:
            for field in (
                "calib_camera_intrinsic_path",
                "calib_virtuallidar_to_camera_path",
                "calib_virtuallidar_to_world_path",
                "label_camera_std_path",
                "label_lidar_std_path",
            ):
                assert (
                    names[INF + r[field]] == 1 and Path(r[field]).stem == r["frame_id"]
                )
            assert names[PREFIX + "/maps/" + r["intersection_loc"] + ".json"] == 1
            assert (
                Path(r["image_path"]).stem
                == Path(r["pointcloud_path"]).stem
                == r["frame_id"]
            )
            scenes[r["sequence_id"]].append(r)
    report = []
    for seq, rr in sorted(scenes.items()):
        assert len({(r["intersection_loc"], r["camera_id"]) for r in rr}) == 1
        ts = [int(r["image_timestamp"]) for r in rr]
        gaps = [b - a for a, b in zip(ts, ts[1:])]
        splits = rr[0]["valid_frames_splits"]
        assert all(r["valid_frames_splits"] == splits for r in rr)
        report.append(
            dict(
                sequence=seq,
                intersection=rr[0]["intersection_loc"],
                frames=len(rr),
                valid_splits=len(splits),
                elapsed_s=(ts[-1] - ts[0]) / 1e6,
                min_gap_s=min(gaps) / 1e6,
                max_gap_s=max(gaps) / 1e6,
            )
        )
    return report


if __name__ == "__main__":
    data = check(Path(sys.argv[1]))
    w = csv.DictWriter(sys.stdout, fieldnames=data[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(data)
