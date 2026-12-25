"""Build features for all detections using calibration and disjoint unlabeled scans. No vehicle answers."""

from space2_cloud import (
    DEV,
    PLAN,
    SOURCE,
    WORK,
    OLD,
    Path,
    catalog,
    anchor,
    align,
    manifest,
    ZipFile,
    PREFIX,
    INF,
    sha,
    json,
    np,
    sys,
    dump,
    defaultdict,
)
from space2_map import smooth, grid, pd
from space1_front import source
from space1_geometry import cal, overlap, norm
from space1_model import FEATURES

KEY = ["site", "seq", "section", "frame", "tid"]
VARIANTS = ("A", "P", "S")


def rays(src, origin):
    front = json.loads((OLD / "front.json").read_bytes())["sha"]
    rows = []
    opt = []
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for k, rr in catalog(src).items():
            site, seq, section = k[1:].split("_")
            assert site in DEV
            p = source(k) / "sort.txt"
            assert front[k] == sha(p)
            pred = defaultdict(dict)
            for line in p.read_text().splitlines():
                f, i, x, y, w, h, _ = map(float, line.split(","))
                pred[int(f)][int(i)] = (2 * x, 2 * y, 2 * (x + w), 2 * (y + h))
            for f, g in pred.items():
                r = rr[f - 1]
                K, R, t, A, b = cal(z, r)
                M, v = align(A, b, *origin[site])
                O = v - M @ np.linalg.solve(R, t)
                T = M @ np.linalg.inv(K @ R)
                no = len(opt)
                opt.append((O, T))
                ov = overlap(g)
                for i, (l, u, x, y) in g.items():
                    rows.append(
                        (
                            site,
                            seq,
                            int(section),
                            int(r["frame_id"]),
                            i,
                            (l + x) / 2,
                            (u + y) / 2,
                            x - l,
                            y - u,
                            ov[i],
                            no,
                        )
                    )
    obs = pd.DataFrame(rows, columns=KEY + ["u", "v", "w", "h", "overlap", "no"])
    assert len(obs) == 70232 and not obs.duplicated(KEY).any()
    return obs, np.stack([o for o, t in opt]), np.stack([t for o, t in opt])


def project(g, O, T, world, coef):
    a = g.copy()
    A, b = world
    x = a.u.to_numpy()
    y = a.v.to_numpy()
    pix = np.column_stack((x, y, np.ones(len(a))))
    ray = np.einsum("nij,nj->ni", T, pix)
    normal = np.column_stack((-coef[:, :2], np.ones(len(a))))
    numer = coef[:, 2] - (O * normal).sum(1)

    def pos(r, h):
        den = (r * normal).sum(1)
        scale = (numer + h) / den
        hit = O + scale[:, None] * r - [0.0, 0.0, h]
        assert np.all((den < -1.0e-8) & (scale > 0)), "invalid forward intersection"
        return hit @ A[:2].T + b[:2], hit, scale

    base, hit, s = pos(ray, 0.8)
    D = (base - pos(ray, 0)[0]) / 0.8
    a["ph"] = abs(s * a.h * norm(T[:, :, 1]))
    a["pw"] = abs(s * a.w * norm(T[:, :, 0]))
    a["aspect"] = a.w / a.h
    a["sens"] = norm(D)
    a["dist"] = norm(base - (O @ A[:2].T + b[:2]))
    a["bearing"] = np.arctan2(ray[:, 1], ray[:, 0])
    a["perpx"] = norm(pos(ray + T[:, :, 1], 0.8)[0] - base)
    a["sidepx"] = norm(pos(ray + T[:, :, 0], 0.8)[0] - base)
    a["margin"] = np.minimum.reduce(
        [a.u - a.w / 2, 1920 - a.u - a.w / 2, a.v - a.h / 2, 1080 - a.v - a.h / 2]
    )
    a["edge"] = a.margin <= 3
    a["bx"], a["by"] = base.T
    a["dx"], a["dy"] = D.T
    assert np.isfinite(a[FEATURES].astype(float)).all().all() and a.sens.min() > 1.0e-6
    return a, hit


def main(src):
    rec = json.loads((WORK / "maps.json").read_bytes())
    assert rec["scans"] == sha(WORK / "scans.json")
    meta = json.loads((WORK / "scans.json").read_bytes())
    assert meta["plan"] == sha(PLAN) and meta["prior"] == sha(SOURCE)
    assert json.loads(SOURCE.read_bytes())["front"] == sha(OLD / "front.json")
    groups, parts = manifest(src)
    assert {s: list(t) for s, t in parts.items()} == meta["parts"]
    origin = anchor(src, groups, parts)
    t, cam, mat = rays(src, origin)
    t["part"] = t.seq.map(lambda s: parts[s][1])
    frames = defaultdict(list)
    for (site, f), g in t.groupby(["site", "part"]):
        assert site in DEV
        path = WORK / f"tiles_{site}_{1-f}.pkl"
        assert sha(path) == rec["files"][path.name]
        cells = pd.read_pickle(path)
        coef = np.array([rec["coeff"][seq] for seq in g.seq])
        pcoef = np.tile(rec["coeff"][site + "_" + str(1 - f)], (len(g), 1))
        inputs = (g, cam[g.no], mat[g.no], origin[site])
        a, _ = project(*inputs, coef)
        p, hit = project(*inputs, pcoef)
        off, w = smooth(cells, hit[:, 0], hit[:, 1])
        pcoef[:, 2] += off
        s, _ = project(*inputs, pcoef)
        s["dz_surface"] = off
        s["local_mass"] = w
        s["direct"] = np.isin(grid(hit[:, 0], hit[:, 1]), cells.index[cells.use])
        assert np.allclose(s.bx[w == 0], p.bx[w == 0]) and np.allclose(
            s.by[w == 0], p.by[w == 0]
        )
        print(
            site,
            f,
            len(g),
            int(s.direct.sum()),
            (w > 0).sum(),
            np.round(np.percentile(off, [5, 50, 95]), 4),
        )
        for role, obs in zip(VARIANTS, [a, p, s]):
            frames[role].append(obs)
    hashed = {}
    for role in VARIANTS:
        d = pd.concat(frames[role]).sort_index()
        assert d[KEY].equals(t[KEY])
        path = WORK / f"input_{role}.pkl"
        d.drop(columns="no").to_pickle(path)
        hashed[role] = sha(path)
    dump(
        WORK / "features.json",
        dict(maps=sha(WORK / "maps.json"), files=hashed, n=len(t)),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
