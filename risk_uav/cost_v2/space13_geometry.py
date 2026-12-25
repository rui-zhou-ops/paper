"""Decompose the frozen Y and K residuals; hold estimated heights, maps and weights fixed."""

from space3_motion import np, pd, read, norm, xy, KEY, json
from space1_front import WORK

DOT = ["box", "anchor", "height", "ground", "axis", "motion"]


def mv(m, v):
    return np.einsum("nij,nj->ni", m, v)


def geometry(d, out, prior):
    mat = (
        d[["seq", "frame"]]
        .merge(read(out / "matrix.csv"), how="left", validate="many_to_one")
        .iloc[:, 2:]
        .to_numpy()
    )
    fields = np.split(mat, np.cumsum([9, 9, 3, 9, 3, 9, 3, 9]), axis=1)
    K, R, t, A, b, M, v, A0, b0 = [
        a.reshape(-1, 3, 3) if a.shape[1] == 9 else a for a in fields
    ]
    x = d[["X", "Y", "Z"]].to_numpy()
    target = d[["tx", "ty"]].to_numpy()
    assert norm((mv(A, x) + b)[:, :2] - target).max() < 1e-6
    image = mv(K, mv(R, x) + t)
    uv = image[:, :2] / image[:, 2:]
    box = d[["u", "v"]].to_numpy()
    gt = d[["gu", "gv"]].to_numpy()
    d["center_shift"] = box[:, 1] - uv[:, 1]
    d["anchor_shift"] = gt[:, 1] - uv[:, 1]
    T = np.linalg.inv(K @ R)
    O = -mv(np.linalg.inv(R), t)
    planes = json.loads((WORK / "planes.json").read_bytes())
    maps = json.loads((WORK.parent / "space2/maps.json").read_bytes())["coeff"]
    p = d[KEY].merge(
        read(
            prior / "positions.csv",
            usecols=KEY + ["part", "dz_surface", "influence", "S_x", "S_y"],
        ),
        how="left",
        validate="one_to_one",
    )
    l = d[KEY].merge(
        pd.read_pickle(WORK.parent / "space4/input_L.pkl")[KEY + ["offset4"]],
        how="left",
        validate="one_to_one",
    )
    assert p.notna().all().all() and l.notna().all().all()
    first = np.array([planes[seq]["coef"] for seq in d.seq])
    common = np.array(
        [maps[s + "_" + str(1 - int(part))] for s, part in zip(d.site, p.part)]
    )
    alpha = d.alpha.to_numpy()
    w = p.influence.to_numpy()
    vals = np.zeros((len(d), 5, 2))
    other = np.zeros((len(d), 2))
    unit = np.array([0, 0, 1.0])
    for role, coord, weight in [
        ("H", xy(d, "H"), (1 - alpha) * (1 - w)),
        ("S", xy(p, "S"), (1 - alpha) * w),
        ("L", xy(d, "L"), alpha),
    ]:
        if role == "H":
            Z, U, cam, rot, bias, coef = x, T, O, A, b, first
        else:
            Z, U, cam, rot, bias = mv(M, x) + v, M @ T, mv(M, O) + v, A0, b0
            coef = common.copy()
            coef[:, 2] += (p.dz_surface if role == "S" else l.offset4).to_numpy()
        n = np.column_stack([-coef[:, :2], np.ones(len(d))])
        num = coef[:, 2] - (cam * n).sum(1)

        def project(px, h):
            ray = mv(U, np.c_[px, np.ones(len(px))])
            den = (n * ray).sum(1)
            assert den.max() < -1e-8
            z = (
                cam
                + ((num + h) / den)[:, None] * ray
                - np.asarray(h).reshape(-1, 1) * unit
            )
            return (mv(rot, z) + bias)[:, :2]

        zero = project(box, 0)
        derivative = project(box, 1) - zero
        # Recover the original effective height from the frozen output.
        h = ((coord - zero) * derivative).sum(1) / (derivative**2).sum(1)
        assert norm(project(box, h) - coord).max() < 1e-5
        if "lu" in d:
            other += weight[:, None] * project(d[["lu", "lv"]].to_numpy(), h)
        q = project(gt, h)
        r = project(uv, h)
        # Reference box half-height only provides an algebraic intermediate.
        half = project(uv, d.height.to_numpy() / 2)
        center = project(uv, (Z * n).sum(1) - coef[:, 2])
        vals += weight[:, None, None] * np.stack(
            [coord - q, q - r, r - half, half - center, center - target], axis=1
        )
    k = xy(d, "K")
    y = xy(d, "Y")
    assert norm(vals.sum(1) - (y - target)).max() < 1e-5
    all_terms = np.concatenate([vals, (k - y)[:, None, :]], axis=1)
    for name, a in zip(DOT, all_terms.transpose(1, 0, 2)):
        d[name + "_size"] = norm(a)
        d[name + "_dot"] = (a * (k - target)).sum(1)
    d["geom_size"] = norm(vals[:, 2:].sum(1))
    d["box_fixed"] = norm(k - target - vals[:, 0])
    d["center_fixed"] = norm(k - target - vals[:, :2].sum(1))
    d["Y_center"] = norm(vals[:, 2:].sum(1))
    d["Y_box"] = norm(y - target - vals[:, 0])
    if "lu" in d:
        d["ray_l"] = norm(other - target)
        d["ray_ll"] = norm(other - d[["lx", "ly"]].to_numpy())
    return d
