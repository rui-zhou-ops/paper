"""Cross-map low quantiles of scan-level order statistics. No vehicle labels."""

from space3_motion import (
    DEV,
    HERE,
    KEY,
    guard,
    hashed,
    save,
    norm,
    Path,
    json,
    np,
    pd,
    sys,
    threadpool_limits,
)
from space2_project import WORK, PLAN, sha, manifest, anchor, rays, project
from scipy.spatial import cKDTree

PUBLIC = HERE / "results/space4"
LOCK = HERE / "SPACE4_PLAN.md"
CACHE = WORK.parent / "space4"
LEVELS = {"L": 10, "L25": 25, "L50": 50}


def tiles(seqs, meta, plane):
    pieces = []
    for s in seqs:
        p = WORK / "scan" / (s + ".npz")
        assert sha(p) == meta["files"][s]
        with np.load(p) as m:
            x = m["tiles"]
            assert not pd.DataFrame(x[:, :2]).duplicated().any()
            pieces.append(x[:, [1, 4]])
    t = pd.DataFrame(np.vstack(pieces), columns=["key", "z"])
    t["key"] = t.key.astype(int)
    g = t.groupby("key").z
    h = g.quantile([0.1, 0.25, 0.5]).unstack()
    h.columns = ["q10", "q25", "q50"]
    h["n"] = g.size()
    h["x"] = h.index // 100 * 5 + 2.5
    h["y"] = (h.index % 100 - 40) * 3 + 1.5
    h["base"] = plane[0] * h.x + plane[1] * h.y + plane[2]
    h["reliable"] = np.minimum(1, h.n / 30) / (1 + ((h.q25 - h.q10) / 0.15) ** 2)
    return h


def eligible(d, level):
    e = d["q" + str(level)] - d.base
    return (d.n >= 10) & e.between(-1.5, 0.6)


def surface(cells, level, xy):
    t = cells[eligible(cells, level)]
    assert len(t) > 0
    z = (t["q" + str(level)] - t.base).to_numpy()
    axis = [20.0, 10.0]
    tree = cKDTree(t[["x", "y"]].to_numpy() / axis)
    # Ellipse is inside a 40 by 20 rectangle on a 5 by 3 lattice.
    dist, i = tree.query(xy / axis, k=80, distance_upper_bound=1.0)
    w = np.maximum(0.0, 1 - dist**2) ** 2 * np.r_[t.reliable.to_numpy(), 0][i]
    total = w.sum(axis=1)
    value = np.r_[z, 0][i]
    order = np.argsort(value, axis=1, kind="stable")
    cs = np.cumsum(np.take_along_axis(w, order, axis=1), axis=1)
    j = np.arange(len(xy))
    pick = order[j, np.argmax(cs >= total[:, None] * 0.5, axis=1)]
    med = value[j, pick]
    corr = np.clip(med * total / (1 + total), -1.25, 0.35)
    assert np.isfinite(corr).all() and np.all(corr[total == 0] == 0)
    return corr, total


def grids():
    meta = json.loads((WORK / "scans.json").read_bytes())
    maps = json.loads((WORK / "maps.json").read_bytes())
    assert maps["scans"] == sha(WORK / "scans.json") and sha(PLAN) == meta["plan"]
    z = {}
    info = []
    transfer = []
    for site in DEV:
        for fold in (0, 1):
            seqs = [s for s, t in meta["parts"].items() if t == [site, fold]]
            plane = np.array(maps["coeff"][f"{site}_{fold}"])
            d = tiles(seqs, meta, plane)
            z[site, fold] = (plane, d, seqs)
            for role, level in LEVELS.items():
                for band, mask in [("all", d.x >= 0), ("120+", d.x >= 120)]:
                    u = d[mask]
                    v = u[eligible(u, level)]
                    info.append(
                        dict(
                            site=site,
                            map_part=fold,
                            method=role,
                            band=band,
                            sequences=len(seqs),
                            total=len(u),
                            repeated=(u.n >= 10).sum(),
                            used=len(v),
                            mass=v.reliable.sum(),
                        )
                    )
        for f in (0, 1):
            p, d, seqs = z[site, f]
            p1, t, oth = z[site, 1 - f]
            assert set(seqs).isdisjoint(oth)
            for role, level in LEVELS.items():
                col = "q" + str(level)
                a = d[eligible(d, level)]
                b = t[eligible(t, level)]
                shared = a.index.intersection(b.index)
                delta = (a.loc[shared, col] - b.loc[shared, col]).abs()
                y = b.copy()
                shift, mass = surface(d, level, y[["x", "y"]].to_numpy())
                base = y.x * p[0] + y.y * p[1] + p[2]
                for band, mask in [("all", y.x >= 0), ("120+", y.x >= 120)]:
                    diff = delta[delta.index.isin(y.index[mask])]
                    transfer.append(
                        dict(
                            site=site,
                            map_part=f,
                            method=role,
                            band=band,
                            valid=mask.sum(),
                            direct=len(diff),
                            direct_abs=diff.mean(),
                            supported=(mass[mask] > 0).sum(),
                            plane=abs(y[col] - base)[mask].mean(),
                            corrected=abs(y[col] - base - shift)[mask].mean(),
                        )
                    )
    return z, meta, pd.DataFrame(info), pd.DataFrame(transfer)


def make(src):
    CACHE.mkdir(exist_ok=True)
    z, meta, info, transfer = grids()
    groups, parts = manifest(src)
    assert {s: list(t) for s, t in parts.items()} == meta["parts"]
    origin = anchor(src, groups, parts)
    obs, cam, mat = rays(src, origin)
    obs["part"] = obs.seq.map(lambda s: parts[s][1])
    features = {m: [] for m in LEVELS}
    checks = []
    old = pd.read_pickle(WORK / "input_P.pkl").set_index(KEY)
    for (site, part), g in obs.groupby(["site", "part"]):
        plane, cells, seqs = z[site, 1 - part]
        assert site in DEV and set(g.seq).isdisjoint(seqs)
        args = (g, cam[g.no], mat[g.no], origin[site])
        coef = np.tile(plane, (len(g), 1))
        h, hit = project(*args, coef)
        v = old.loc[pd.MultiIndex.from_frame(g[KEY])]
        assert np.allclose(
            v[["bx", "by", "sens"]], h[["bx", "by", "sens"]], atol=1e-7, rtol=0
        )
        for role, level in LEVELS.items():
            dz, mass = surface(cells, level, hit[:, :2])
            c = coef.copy()
            c[:, 2] += dz
            a, _ = project(*args, c)
            a["offset4"] = dz
            a["mass4"] = mass
            features[role].append(a)
            for band, mask in [("all", h.dist >= 0), ("coarse120+", h.dist >= 120)]:
                checks.append(
                    dict(
                        site=site,
                        part=part,
                        map_part=1 - part,
                        method=role,
                        band=band,
                        n=mask.sum(),
                        supported=(mass[mask] > 0).sum(),
                        avg=dz[mask].mean(),
                        avg_abs=abs(dz[mask]).mean(),
                        max_abs=abs(dz[mask]).max() if mask.any() else None,
                    )
                )
    files = {}
    for role, v in features.items():
        t = pd.concat(v).sort_index()
        assert (
            len(t) == 70232 and not t.duplicated(KEY).any() and t[KEY].equals(obs[KEY])
        )
        target = CACHE / ("input_" + role + ".pkl")
        t.to_pickle(target)
        files[role] = sha(target)
    save(PUBLIC / "maps.csv", info)
    save(PUBLIC / "consistency.csv", transfer)
    save(PUBLIC / "projection.csv", pd.DataFrame(checks))
    save(
        PUBLIC / "terrain.json",
        dict(
            plan=hashed(LOCK),
            prior=hashed(HERE / "results/space3/diagnosis.json"),
            features=files,
            scans=sha(WORK / "scans.json"),
            tables={
                name: hashed(PUBLIC / (name + ".csv"))
                for name in ["maps", "consistency", "projection"]
            },
        ),
    )
    print(info[info.method == "L"].to_string(index=False))
    print(
        transfer[(transfer.method == "L") & (transfer.band == "120+")]
        .round(3)
        .to_string(index=False)
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        make(Path(sys.argv[1]))
