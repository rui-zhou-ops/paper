"""Fetch only the required members of public, non-commercial LUMPI archives.
Run after reading https://data.uni-hannover.de/en/dataset/lumpi and CC BY-NC 3.0.
"""

from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import struct, zlib, requests, csv, hashlib, time

HERE = Path(__file__).resolve().parent
D = HERE.parents[1] / "private_review/long_road"
URL = "https://data.uni-hannover.de/vault/ikg/busch/LUMPI/"


def part(archive, lo, hi):
    for k in range(4):
        try:
            with requests.get(
                URL + archive,
                headers={"Range": f"bytes={lo}-{hi}"},
                timeout=90,
                stream=True,
            ) as res:
                res.raise_for_status()
                if res.status_code != 206 or not res.headers[
                    "Content-Range"
                ].startswith(f"bytes {lo}-{hi}/"):
                    raise ValueError("Range response mismatch")
                b = res.content
                if len(b) != hi - lo + 1:
                    raise ValueError("Short range")
                return b
        except requests.RequestException:
            if k == 3:
                raise
            time.sleep(2**k)


def member(arc, total, name):
    # Each selected ZIP is single-volume even where the filename ends in .001.
    bias = total - 90000
    with ZipFile(BytesIO(part(arc, bias, total - 1))) as z:
        info = z.getinfo(name)
    start = info.header_offset + bias
    header = part(arc, start, start + 29)
    if header[:4] != b"PK\x03\x04" or info.compress_type != 8:
        raise ValueError("ZIP layout")
    start += 30 + sum(struct.unpack_from("<HH", header, 26))
    end = start + info.compress_size
    step = 12 * 1024**2
    crc = size = 0
    dec = zlib.decompressobj(-15)
    for i in range(start, end, step):
        buf = dec.decompress(part(arc, i, min(i + step, end) - 1))
        crc = zlib.crc32(buf, crc)
        size += len(buf)
        yield buf
    if not dec.eof or crc != info.CRC or size != info.file_size:
        raise ValueError("Member checksum")


def main():
    D.mkdir(exist_ok=True, parents=True)
    with (HERE / "results/lumpi/digests.csv").open() as f:
        expected = {r["input"]: r["sha256"] for r in csv.DictReader(f)}
    files = {
        "meta.json": "meta.json",
        "HD_map_lumpi_polylines.csv": "HD_map/lumpi_polylines.csv",
        "scan1.ply": (
            "test_data.zip",
            879095994,
            "test_data/Measurement4/lidar/000001.ply",
        ),
        "Label.csv": ("labels.zip", 1114529566, "Label/Measurement4/Label.csv"),
        "m4c6.mp4": ("Measurement4/cam.zip.001", 2107287937, "cam/6/video.mp4"),
    }
    for k, v in files.items():
        path = D / k
        tmp = D / (k + ".part")
        if not path.exists():
            if isinstance(v, str):
                res = requests.get(URL + v, timeout=90)
                res.raise_for_status()
                data = [res.content]
            else:
                data = member(*v)
            with tmp.open("wb") as fp:
                for b in data:
                    fp.write(b)
        with (path if path.exists() else tmp).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected[k]:
                raise ValueError(k)
        if not path.exists():
            tmp.rename(path)
        print("verified", k, flush=True)


if __name__ == "__main__":
    main()
