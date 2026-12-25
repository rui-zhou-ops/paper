"""Frozen by-site partition. Only development images are accessed."""

from collections import defaultdict, Counter
from pathlib import Path
from zipfile import ZipFile
import sys, json, hashlib
from spd_inventory import IMAGE, INF, PREFIX
from fixed_pilot import LOCAL, HERE, WEIGHTS, sha

DEV = ("08", "09", "10", "13")
HELD = ("06", "16")
WORK = LOCAL / "space1"
OUT = HERE / "results/space1"
SPLIT = HERE / "SPACE1_SPLIT.md"
HIST = LOCAL / "2026-12-23/spd_pilot_251"
if not __debug__:
    raise ValueError("Do not disable assertions")


def save(p, data):
    p.parent.mkdir(exist_ok=True, parents=True)
    if p.exists():
        if p.read_bytes() != data:
            raise FileExistsError(p)
    else:
        with p.open("xb") as f:
            f.write(data)


def catalog(path):
    with ZipFile(path / (PREFIX + ".zip")) as z:
        rows = json.loads(z.read(INF + "data_info.json"))
    seq = defaultdict(list)
    sensors = defaultdict(set)
    for r in rows:
        s = r["intersection_loc"][-2:]
        assert s in DEV + HELD
        sensors[s].add(r["camera_ip"])
        seq[r["sequence_id"]].append(r)
    assert (
        all(len(x) == 1 for x in sensors.values())
        and len(set.union(*sensors.values())) == 6
    )
    manifest = "site,sequence,split,frames,valid_sections\n"
    units = {}
    n = Counter()
    for key, rr in sorted(seq.items()):
        s = rr[0]["intersection_loc"][-2:]
        assert all(a["intersection_loc"] == "yizhuang" + s for a in rr)
        splits = rr[0]["valid_frames_splits"]
        part = "development" if s in DEV else "reserved"
        manifest += f"{s},{key},{part},{len(rr)},{len(splits)}\n"
        n[part] += len(rr)
        if s in HELD:
            continue
        grouped = []
        for j, g in enumerate(splits):
            frames = [
                x
                for x in rr
                if g["start_frame_id"] <= x["frame_id"] <= g["end_frame_id"]
            ]
            assert len(frames) > 0
            grouped += frames
            units[f"s{s}_{key}_{j}"] = frames
        assert grouped == rr
    assert n == dict(development=7480, reserved=3795)
    assert len(units) == 57 and len(seq) == 67 and len(units["s09_0058_0"]) == 251
    save(OUT / "partition.csv", manifest.encode())
    return units


def source(k):
    return HIST / "front/spd_yizhuang09" if k == "s09_0058_0" else WORK / "front" / k


def main(src):
    import numpy as np
    import cv2
    from new_tracks import run

    cv2.setNumThreads(1)
    units = catalog(src)
    done = {}
    sizes = {}
    with ZipFile(src / (IMAGE + ".zip")) as im:
        for k, rr in units.items():
            if k == "s09_0058_0":
                seal = json.loads((HIST / "receipt.json").read_bytes())
                assert seal == {
                    key: value
                    for key, value in json.loads(
                        (HERE / "results/spd_0058/receipt.json").read_bytes()
                    ).items()
                    if key in seal
                }
                for key, value in seal["hashes"].items():
                    assert sha(HIST / key) == value
                done[k] = seal["frames"]
                continue
            folder = WORK / "frames" / k
            photo_digest = hashlib.sha256()
            for i, r in enumerate(rr, 1):
                data = im.read(IMAGE + "/" + Path(r["image_path"]).name)
                photo_digest.update(data)
                a = cv2.imdecode(np.frombuffer(data, np.uint8), 1)
                assert a.shape == (1080, 1920, 3), (k, a.shape)
                a = cv2.resize(a, (960, 540), interpolation=cv2.INTER_AREA)
                ok, jpg = cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 97])
                assert ok
                save(folder / f"img{i:06d}.jpg", jpg.tobytes())
            done[k] = photo_digest.hexdigest()
            if not (source(k) / "frames.sha256").exists():
                sizes[k] = len(rr)
            print("ready", k, len(rr), flush=True)
    if sizes:
        run(
            WORK / "frames",
            WEIGHTS,
            WORK / "front",
            list(sizes),
            sizes,
            {x: 960 for x in sizes},
        )
    for k in units:
        if k != "s09_0058_0":
            d = hashlib.sha256()
            for p in sorted((WORK / "frames" / k).glob("*.jpg")):
                d.update(p.read_bytes())
            assert (source(k) / "frames.sha256").read_text() == d.hexdigest()
    receipt = {
        "sources": done,
        "sha": {k: sha(source(k) / "sort.txt") for k in units},
        "model": sha(WEIGHTS),
        "split": sha(SPLIT),
    }
    save(WORK / "front.json", json.dumps(receipt, sort_keys=True).encode())
    print("frozen", len(units), sha(WORK / "front.json"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
