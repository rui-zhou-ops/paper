"""Development scans only. Compress each scan to near-plane coefficients and 5 x 3 m returns."""

from space1_ground import (
    catalog,
    cloud,
    index,
    WORK as OLD,
    DEV,
    Path,
    ZipFile,
    INF,
    PREFIX,
    sha,
    HERE,
    json,
    save,
    sys,
    np,
    hashlib,
)
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import io, time

WORK = OLD.parent / "space2"
OUT = HERE / "results/space2"
PLAN = HERE / "SPACE2_PLAN.md"
SOURCE = HERE / "results/space1/receipt.json"


def dump(path, obj):
    save(
        path,
        (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode(),
    )


def manifest(src):
    units = catalog(src)
    groups = defaultdict(list)
    by_seq = defaultdict(list)
    for k, rr in units.items():
        site, seq, section = k[1:].split("_")
        assert site in DEV and all(
            r["intersection_loc"] == "yizhuang" + site and r["sequence_id"] == seq
            for r in rr
        )
        if seq not in groups[site]:
            groups[site].append(seq)
        by_seq[seq].extend(rr)
    parts = {}
    for site, L in groups.items():
        for i, s in enumerate(sorted(L)):
            parts[s] = (site, i % 2)
    assert len(parts) == 49 and sum(map(len, by_seq.values())) == 7480
    return by_seq, parts


def world(z, r):
    assert r["intersection_loc"][-2:] in DEV
    rec = json.loads(z.read(INF + r["calib_virtuallidar_to_world_path"]))
    return np.array(rec["rotation"], float), np.array(
        rec["translation"], float
    ).reshape(3)


def anchor(src, groups, parts):
    with ZipFile(src / (PREFIX + ".zip")) as z:
        return {
            site: world(
                z, groups[min(s for s, (c, f) in parts.items() if c == site)][0]
            )
            for site in DEV
        }


def align(A, b, A0, b0):
    # Native virtual lidar -> fixed, site-local Cartesian frame.
    return np.linalg.solve(A0, A), np.linalg.solve(A0, b - b0)


def plane(p):
    x, y, z = p.T
    keep = (x > 12) & (x < 62) & (np.abs(y) < 12) & (z > -2.1) & (z < -1.25)
    if keep.sum() < 500:
        return np.full(3, np.nan)
    mat = np.c_[x[keep], y[keep], np.ones(keep.sum())]
    obs = z[keep]
    use = np.ones(len(obs), bool)
    for tol in [0.15, 0.09, 0.07, 0.06, 0.06]:
        if use.sum() < 500:
            return np.full(3, np.nan)
        a = mat[use]
        b = obs[use]
        coef = np.linalg.solve(a.T @ a, a.T @ b)
        use = abs(mat @ coef - obs) < tol
    return coef if use.sum() >= 500 else np.full(3, np.nan)


def tiles(p, frame):
    x, y, z = p.T
    take = (x >= 0) & (x < 260) & (abs(y) < 90) & (abs(z + 1.68) <= 1.5)
    x, y, z = x[take], y[take], z[take]
    i = np.floor(x).astype(np.int32)
    j = np.floor(y).astype(np.int32)
    key = i // 5 * 100 + (j // 3 + 40)
    sub = 1 << ((i % 5) * 3 + (j % 3))
    order = np.lexsort((z, key))
    key = key[order]
    z = z[order]
    first = np.r_[0, np.flatnonzero(np.diff(key)) + 1]
    counts = np.diff(np.r_[first, len(z)])
    mask = np.bitwise_or.reduceat(sub[order], first)
    lo = z[first + ((counts - 1) * 0.2).astype(int)]
    return np.column_stack(
        (np.full(len(first), frame), key[first], counts, mask, lo)
    ).astype(np.float32)


def process(args):
    src, seq, site, H, rr, origin, idx = args
    assert site in DEV
    file = WORK / "scan" / (seq + ".npz")
    if file.exists():
        data = np.load(file, allow_pickle=False)
        assert str(data["meta"]) == H and len(data["coef"]) == len(rr)
        return seq, sha(file)
    arrays = []
    coef = []
    dig = hashlib.sha256()
    old = json.loads((OLD / "planes.json").read_bytes())[seq]
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for f, r in enumerate(rr):
            assert r["sequence_id"] == seq and r["intersection_loc"][-2:] == site
            p, sig = cloud(src, r, idx)
            if f == 0:
                assert old["cloud"] == sig
            M, b = align(*world(z, r), *origin)
            dig.update(sig.encode())
            dig.update(M.tobytes())
            dig.update(b.tobytes())
            p = p @ M.T + b
            coef.append(plane(p))
            arrays.append(tiles(p, f))
    buf = io.BytesIO()
    np.savez(
        buf, coef=coef, tiles=np.concatenate(arrays), meta=H, digest=dig.hexdigest()
    )
    save(file, buf.getvalue())
    return seq, sha(file)


def run(src):
    src = src.resolve()
    groups, parts = manifest(src)
    origins = anchor(src, groups, parts)
    idx = index(src)
    tasks = []
    for seq, rr in groups.items():
        site, fold = parts[seq]
        sel = {
            Path(r["pointcloud_path"]).name: idx[Path(r["pointcloud_path"]).name]
            for r in rr
        }
        assert len(sel) == len(rr)
        h = hashlib.sha256(
            json.dumps(
                [sha(PLAN), sha(Path(__file__)), rr, sel], sort_keys=True
            ).encode()
        ).hexdigest()
        tasks.append((src, seq, site, h, rr, origins[site], sel))
    rec = {}
    start = time.time()
    with ProcessPoolExecutor(4) as pool:
        for seq, code in pool.map(process, tasks):
            rec[seq] = code
            print(
                seq,
                len(rec),
                sum(len(groups[x]) for x in rec),
                round(time.time() - start, 1),
                flush=True,
            )
    dump(
        WORK / "scans.json",
        dict(files=rec, parts=parts, plan=sha(PLAN), prior=sha(SOURCE)),
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
