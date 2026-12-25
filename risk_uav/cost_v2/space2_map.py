"""Cross-fitted terrain surfaces. No vehicle boxes or labels needed."""

from space2_cloud import DEV, PLAN, SOURCE, WORK, OUT, sha, save, dump, np, json
import pandas as pd
from scipy.spatial import cKDTree
import hashlib


def write(tab, name):
    tab = pd.DataFrame(tab)
    save(
        OUT / (name + ".csv"),
        tab.to_csv(index=False, float_format="%.11g", lineterminator="\n").encode(),
    )
    return tab


def grid(x, y):
    return np.floor(x / 5).astype(int) * 100 + np.floor(y / 3).astype(int) + 40


def fuse(seq):
    arrays = []
    coefs = []
    for s in seq:
        with np.load(WORK / "scan" / (s + ".npz")) as data:
            arrays.append(data["tiles"])
            coefs.append(data["coef"])
    C = np.vstack(coefs)
    good = C[np.isfinite(C).all(axis=1)]
    assert len(good) > len(C) / 2
    plane = np.median(good, axis=0)
    a = pd.DataFrame(
        np.vstack(arrays), columns=["frame", "key", "count", "mask", "low"]
    )
    a["key"] = a.key.astype(int)
    b = a.groupby("key")
    h = b.low.quantile([0.25, 0.50, 0.75]).unstack()
    keys = h.index.to_numpy()
    X = (keys // 100 + 0.5) * 5
    Y = (keys % 100 - 40 + 0.5) * 3
    W = np.column_stack([X, Y, np.ones(len(X))])
    spread = h[0.75] - h[0.25]
    mask = b["mask"].agg(
        lambda x: int(np.bitwise_or.reduce(x.to_numpy(dtype=np.int32))).bit_count()
    )
    cells = pd.DataFrame(
        dict(
            x=X,
            y=Y,
            frames=b.size(),
            pts=b["count"].sum(),
            bins=mask,
            iqr=spread,
            z=h[0.50],
            offset=h[0.50] - W @ plane,
        ),
        index=h.index,
    )
    cells["stable"] = (
        (cells.pts >= 10)
        & (cells.frames >= 5)
        & (cells.bins >= 3)
        & (cells.iqr <= 0.20)
    )
    cells["use"] = cells.stable & cells.offset.between(-0.65, 0.35)
    return plane, cells, len(C), len(good)


def smooth(cells, x, y):
    usable = cells[cells.use]
    q = usable[["x", "y"]].to_numpy() / [15.0, 9.0]
    ref = usable.offset.to_numpy()
    tree = cKDTree(q)
    loc = np.column_stack((x, y)) / [15.0, 9.0]
    # At most 36 centres in the open ellipse on this rectangular lattice.
    dist, idx = tree.query(loc, k=36, distance_upper_bound=1.0)
    k = np.maximum(0, 1 - dist**2) ** 2
    w = k.sum(1)
    corr = (k * np.r_[ref, 0][idx]).sum(1) / (w + 1.0)
    return np.clip(corr, -0.45, 0.25), w


def main():
    meta = json.loads((WORK / "scans.json").read_bytes())
    assert meta["plan"] == sha(PLAN) and meta["prior"] == sha(SOURCE)
    assert {s[0] for s in meta["parts"].values()} == set(DEV)
    coeff = {}
    maps = {}
    split = []
    audit = []
    check = []
    for seq, (site, part) in sorted(meta["parts"].items()):
        p = WORK / "scan" / (seq + ".npz")
        assert meta["files"][seq] == sha(p)
        with np.load(p) as m:
            assert np.isfinite(m["coef"][0]).all()
            coeff[seq] = m["coef"][0].tolist()
            split.append(
                dict(
                    site=site,
                    seq=seq,
                    part=part,
                    map_part=1 - part,
                    scans=len(m["coef"]),
                )
            )
    for site in DEV:
        for f in [0, 1]:
            seq = sorted(s for s, t in meta["parts"].items() if t == [site, f])
            plane, c, n, nfit = fuse(seq)
            maps[site, f] = (plane, c)
            audit.append(
                dict(
                    site=site,
                    map_part=f,
                    sequences=len(seq),
                    scans=n,
                    planes=nfit,
                    tiles=len(c),
                    stable=c.stable.sum(),
                    used=c.use.sum(),
                    stable90=(c.use & (c.x >= 90)).sum(),
                    stable120=(c.use & (c.x >= 120)).sum(),
                )
            )
            c.to_pickle(WORK / f"tiles_{site}_{f}.pkl")
            coeff[site + "_" + str(f)] = plane.tolist()
        for f in [0, 1]:
            plane, g = maps[site, 1 - f]
            _, ref = maps[site, f]
            # Symmetric stability criteria, applied to mutually disjoint scans.
            v = ref[ref.use].copy()
            corr, w = smooth(g, v.x, v.y)
            v["P"] = abs(v.z - (plane[0] * v.x + plane[1] * v.y + plane[2]))
            v["S"] = abs(v.z - (plane[0] * v.x + plane[1] * v.y + plane[2] + corr))
            v["nearby"] = w > 0
            v["shared"] = v.index.isin(g[g.use].index)
            for band, mask in [
                ("all", v.x >= 0),
                ("lt60", v.x < 60),
                ("60-90", v.x.between(60, 90, inclusive="left")),
                ("90-120", v.x.between(90, 120, inclusive="left")),
                ("120+", v.x >= 120),
            ]:
                z = v[mask]
                check.append(
                    dict(
                        site=site,
                        part=f,
                        band=band,
                        n=len(z),
                        nearby=z.nearby.sum(),
                        shared=z.shared.sum(),
                        P=z.P.mean(),
                        S=z.S.mean(),
                        P90=z.P.quantile(0.9),
                        S90=z.S.quantile(0.9),
                    )
                )
    write(split, "split")
    print(write(audit, "map").to_string(index=False))
    w = write(check, "terrain")
    print(w[w.band == "all"].round(4).to_string(index=False))
    dump(
        WORK / "maps.json",
        dict(
            coeff=coeff,
            scans=sha(WORK / "scans.json"),
            files={p.name: sha(p) for p in (WORK).glob("tiles_*.pkl")},
        ),
    )


if __name__ == "__main__":
    main()
