"""Road fit from one scan per sequence. No vehicle answers in this module."""

from space1_front import *
from spd_inventory import LIDAR
from spd_project import np, pd
from pypcd4 import PointCloud
import struct, zlib, io


def index(src):
    locations = {}
    with (src / (LIDAR + ".zip")).open("rb") as f:
        f.seek(-22, 2)
        sig, disk, start, count, n, length, offset, comment = struct.unpack(
            "<4s4H2LH", f.read()
        )
        assert sig == b"PK\x05\x06" and disk == start == 1 and count == n
        f.seek(offset)
        for _ in range(n):
            h = struct.unpack("<4s6H3L5H2L", f.read(46))
            name = f.read(h[10]).decode().split("/")[-1]
            extra = f.read(h[11])
            f.seek(h[12], 1)
            if name.endswith(".pcd"):
                off = h[16]
                if off == 0xFFFFFFFF:
                    while extra:
                        tag, m = struct.unpack_from("<HH", extra)
                        if tag == 1:
                            assert m == 8
                            off = struct.unpack_from("<Q", extra, 4)[0]
                            break
                        extra = extra[4 + m :]
                    assert off >= 2**32
                locations[name] = h[13], off, h[8], h[7], h[4]
    return locations


def cloud(src, r, idx):
    assert r["intersection_loc"][-2:] in DEV
    name = Path(r["pointcloud_path"]).name
    vol, offset, size, crc, method = idx[name]
    volumes = [src / (LIDAR + ext) for ext in (".z01", ".zip")]
    with volumes[vol].open("rb") as f:
        f.seek(offset)
        h = struct.unpack("<4s5H3L2H", f.read(30))
        assert h[0] == b"PK\x03\x04" and f.read(h[-2]).decode().endswith("/" + name)
        f.seek(h[-1], 1)
        data = f.read(size)
    if len(data) < size:
        with volumes[vol + 1].open("rb") as f:
            data += f.read(size - len(data))
    raw = zlib.decompress(data, -15) if method == 8 else data
    assert zlib.crc32(raw) == crc
    pc = PointCloud.from_fileobj(io.BytesIO(raw)).numpy()[:, :3].astype(float)
    return pc[np.isfinite(pc).all(1)], hashlib.sha256(raw).hexdigest()


def fit(p):
    x, y, z = p.T
    lane = (x > 12) & (x < 62) & (abs(y) < 12)
    keep = lane & (z > -2.1) & (z < -1.25)
    alt = False
    if keep.sum() < 1000 or keep.sum() < 0.35 * lane.sum():
        center = np.median(z[lane & (z < 0)])
        keep = lane & (abs(z - center) < 0.4)
        alt = True
    X = np.c_[x, y, np.ones(len(x))]
    mask = keep.copy()
    for d in [0.15, 0.09, 0.07, 0.06, 0.06]:
        coef = np.linalg.lstsq(X[mask], z[mask], rcond=None)[0]
        mask = keep & (abs(X @ coef - z) < d)
    assert mask.sum() > 500
    return coef, int(mask.sum()), alt


def main(src):
    units = catalog(src)
    idx = index(src)
    records = {}
    for key, rr in units.items():
        seq = key.split("_")[1]
        if seq in records:
            continue
        p, digest = cloud(src, rr[0], idx)
        c, n, alt = fit(p)
        if seq == "0058":
            prev = json.loads((HIST / "receipt.json").read_bytes())
            assert digest == prev["cloud"] and np.allclose(c, prev["ground"])
        records[seq] = dict(coef=c.tolist(), n=n, alt=alt, cloud=digest, site=key[1:3])
        if len([r for r in records.values() if r["site"] == key[1:3]]) <= 2:
            x, y, z = p.T
            g = z - np.c_[x, y, np.ones(len(x))] @ c
            print(
                key,
                n,
                alt,
                c.round(5),
                [
                    (
                        np.round(
                            np.percentile(
                                g[(abs(y) < 13) & (x >= i) & (x < i + 20)], [20, 50]
                            ),
                            2,
                        ).tolist()
                        if np.any((abs(y) < 13) & (x >= i) & (x < i + 20))
                        else "-"
                    )
                    for i in range(10, 175, 20)
                ],
            )
    save(WORK / "planes.json", json.dumps(records, sort_keys=True).encode())
    print(
        "frozen planes",
        len(records),
        sum(r["alt"] for r in records.values()),
        min(r["n"] for r in records.values()),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
