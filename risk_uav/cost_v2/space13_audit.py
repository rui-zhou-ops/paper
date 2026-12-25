"""Post hoc interventions cloned from the frozen trajectory solver, never predictions."""

from space13_geometry import geometry, DOT
from space13_cuts import PUBLIC
from space3_motion import (
    PathSystem,
    DEV,
    KEY,
    Path,
    sys,
    np,
    pd,
    read,
    save,
    norm,
    guard,
    xy,
    scale,
    hashed,
    HERE,
)
from space1_front import WORK
from space7_opt import load

REF = ["seq", "frame", "obj"]


def split(d, p):
    paths = p.path.to_numpy()
    start = np.r_[True, paths[1:] != paths[:-1]]
    key = p[KEY].copy()
    key["ix"] = np.arange(len(p))
    ix = d[KEY].merge(key, how="left", validate="one_to_one").ix.to_numpy()
    assert np.all(np.diff(ix) > 0)
    a = ix[:-1]
    b = ix[1:]
    changed = (np.diff(d.obj.to_numpy()) != 0) & (paths[a] == paths[b])
    d["change"] = np.r_[False, changed]
    d["next_change"] = np.r_[changed, False]
    d["jump"] = np.r_[0, norm(np.diff(d[["tx", "ty"]].to_numpy(), axis=0))]
    d["elapsed"] = np.r_[0, np.diff(d.stamp.to_numpy()) / 1.0e6]
    d["two"] = (d.jump > 20 + 30 * d.elapsed) & d.change
    d["two20"] = (d.jump > 40 + 30 * d.elapsed) & d.change
    d["other_prev"] = np.r_[-1, d.obj.to_numpy()[:-1]]
    d["other_next"] = np.r_[d.obj.to_numpy()[1:], -1]
    left = start.copy()
    right = start.copy()
    left[a[changed] + 1] = True
    right[b[changed]] = True
    ok = np.zeros(len(p), bool)
    ok[ix] = True
    isolate = right | np.r_[False, ok[1:] != ok[:-1]]
    # Same cut count at equal-spaced gaps on each affected paired path.
    regular = start.copy()
    for _, g in d[d.mixed].groupby("path"):
        cnt = int(g.change.sum())
        s = np.arange(1, cnt + 1) * len(g) // (cnt + 1)
        regular[ix[g.index[s]]] = True
    assert left.sum() == right.sum() == regular.sum()
    y = xy(p, "Y")
    for name, mask in [
        ("before", right),
        ("after", left),
        ("isolate", isolate),
        ("even", regular),
    ]:
        pp = p[["stamp"]].copy()
        pp["path"] = mask.cumsum()
        z, info = PathSystem(pp).fit(y, scale(p), 0, 3, True)
        assert info["converged"]
        d[name] = norm(z[ix] - d[["tx", "ty"]].to_numpy())
        if name != "isolate":
            assert (d.loc[~d.mixed, name] - d.loc[~d.mixed, "K"]).abs().max() < 0.0001
        print(name, mask.sum() - start.sum(), info["iterations"], flush=True)
    return d


def conflict(d, refs):
    # Two nearby reference identities may coexist. Neither resolves the image identity.
    for name in ["prev", "next"]:
        r = refs[REF + ["tx", "ty", "xmin", "ymin", "xmax", "ymax"]].rename(
            columns={"obj": "other_" + name}
        )
        o = d[["seq", "frame", "other_" + name]].merge(
            r, how="left", validate="many_to_one"
        )
        area = (
            np.minimum(d.u + d.w / 2, o.xmax) - np.maximum(d.u - d.w / 2, o.xmin)
        ).clip(lower=0) * (
            np.minimum(d.v + d.h / 2, o.ymax) - np.maximum(d.v - d.h / 2, o.ymin)
        ).clip(
            lower=0
        )
        d[name + "_iou"] = area / (
            d.w * d.h + (o.xmax - o.xmin) * (o.ymax - o.ymin) - area
        )
        for method in ["Y", "K"]:
            d[name + "_" + method] = np.hypot(
                d[method + "_x"] - o.tx, d[method + "_y"] - o.ty
            )
    # Can the exact same adjacent ID explain both endpoints better in world space?
    d["coexist"] = d.change & d.prev_iou.notna() & d.next_iou.shift().notna()
    d["competing"] = d.change & ((d.prev_iou >= 0.5) | (d.next_iou.shift() >= 0.5))
    for name in ["Y", "K"]:
        d[name + "_swap"] = d.change & (
            ((d["prev_" + name] <= 5) & (d[name] > 10))
            | ((d["next_" + name].shift() <= 5) & (d[name].shift() > 10))
        )
    b = np.maximum(d.change & d.prev_K.le(5), d.next_change & d.next_K.le(5))
    d["alt_near"] = b
    d["timing_lower"] = (d.K - d.lidar).clip(lower=0)
    return d


def build(prior, risk, seven, out):
    guard(out)
    _, u = load(prior, risk)
    p = read(risk / "positions.csv")
    refs = read(out / "reference.csv")
    assert set(refs.site) == set(DEV) and len(refs) == 72525
    info = pd.read_pickle(WORK / "paired.pkl")[
        KEY
        + [
            "obj",
            "u",
            "v",
            "w",
            "h",
            "gu",
            "gv",
            "Y",
            "Z",
            "height",
            "occ",
            "trunc",
            "overlap",
            "edge",
            "perpx",
            "sens",
        ]
    ]
    d = u.merge(info, on=KEY + ["obj"], how="left", validate="one_to_one")
    d = d.merge(
        p[KEY + ["L_x", "L_y", "H_x", "H_y", "alpha"]],
        on=KEY,
        how="left",
        validate="one_to_one",
    )
    comp = read(out / "compete.csv")
    d = d.merge(comp, on=REF, how="left", validate="one_to_one")
    d = d.merge(
        refs[REF + ["stamp", "lag", "lidar", "tx", "ty"]],
        on=REF + ["stamp"],
        how="left",
        validate="one_to_one",
        suffixes=("", "_ref"),
    )
    assert len(d) == 58946 and d.drop(columns=["gap"]).notna().all().all()
    assert (d.tx - d.tx_ref).abs().max() < 1e-5 and (d.ty - d.ty_ref).abs().max() < 1e-5
    assert d.sort_values(["path", "stamp"]).index.equals(d.index)
    d["mixed"] = d.groupby("path")["obj"].transform("nunique") > 1
    tight = read(seven / "tight.csv").set_index("path")
    d["forced"] = d.path.map(tight.lb) > 10
    d["far"] = d.X >= 120
    for name in ["R", "Y", "K"]:
        d[name + "_err"] = norm(xy(d, name) - d[["tx", "ty"]].to_numpy())
    d = geometry(d, out, prior)
    d["K"] = d.K_err
    d["R"] = d.R_err
    d["Y"] = d.Y_err
    assert (d.K > 10).sum() == 302 and (d.Y > 10).sum() == 331
    d = split(d, p)
    d = conflict(d, refs)
    assert d.change.sum() == 383 and d.two.sum() == 63
    save(out / "audit.csv", d)
    return d


def groups(d):
    for site, v in [("all", d), *d.groupby("site")]:
        for group, h in [
            ("all", v),
            ("far", v[v.far]),
            ("near", v[~v.far]),
            ("mixed", v[v.mixed]),
            ("single", v[~v.mixed]),
            ("forced", v[v.forced]),
            ("mixed_free", v[v.mixed & ~v.forced]),
            ("far_single", v[v.far & ~v.mixed]),
            ("far_mixed", v[v.far & v.mixed]),
        ]:
            if len(h):
                yield site, group, h


def summarize(d, out):
    methods = []
    terms = []
    signs = []
    for site, group, h in groups(d):
        for name in [
            "R",
            "Y",
            "K",
            "before",
            "after",
            "isolate",
            "even",
            "Y_box",
            "Y_center",
            "box_fixed",
            "center_fixed",
        ]:
            for t in (10, 20):
                a = h.K > t
                b = h[name] > t
                methods.append(
                    dict(
                        site=site,
                        group=group,
                        method=name,
                        threshold=t,
                        n=len(h),
                        paths=h.path.nunique(),
                        mean=h[name].mean(),
                        peak=h[name].max(),
                        over=b.sum(),
                        common=(a & b).sum(),
                        only_K=(a & ~b).sum(),
                        only_other=(b & ~a).sum(),
                        hit=(h[name] <= 2).sum(),
                    )
                )
        for band, g in [
            ("all", h),
            ("K10", h[h.K > 10]),
            ("K20", h[h.K > 20]),
            ("new10", h[(h.K > 10) & (h.Y <= 10)]),
            ("safe10", h[h.K <= 10]),
        ]:
            if not len(g):
                continue
            sse = (g.K**2).sum()
            x = dict(
                site=site,
                group=group,
                band=band,
                n=len(g),
                paths=g.path.nunique(),
                tracks=len(g[["seq", "obj"]].drop_duplicates()),
                sse=sse,
            )
            for k in DOT:
                x[k + "_share"] = g[k + "_dot"].sum() / sse
                x[k + "_mean"] = g[k + "_size"].mean()
            x["geom_mean"] = g.geom_size.mean()
            terms.append(x)
            signs.append(
                dict(
                    site=site,
                    group=group,
                    band=band,
                    n=len(g),
                    occ=g.occ.gt(0).sum(),
                    trunc=g.trunc.gt(0).sum(),
                    second50=(g.second >= 0.5).sum(),
                    second30=(g.second >= 0.3).sum(),
                    close=(g.iou - g.second <= 0.1).sum(),
                    alternative=g.alt_near.sum(),
                    low_iou=(g.iou < 0.6).sum(),
                    shift=g.center_shift.abs().median(),
                    vertical=(g.v - g.gv).abs().median(),
                    med_perpx=g.perpx.median(),
                    median_lag=g.lag.abs().median(),
                    max_lag=g.lag.abs().max(),
                    median_lidar=g.lidar.median(),
                    max_lidar=g.lidar.max(),
                    lidar2=(g.lidar > 2).sum(),
                    lower10=(g.timing_lower > 10).sum(),
                    lower20=(g.timing_lower > 20).sum(),
                    geom10=(g.geom_size > 10).sum(),
                    motion10=(g.motion_size > 10).sum(),
                    box10=(g.box_size > 10).sum(),
                )
            )
    jumps = []
    for site, g in [("all", d), *d.groupby("site")]:
        h = g[g.change]
        for group, b in [
            ("all", h),
            ("mandatory10", h[h.two]),
            ("mandatory20", h[h.two20]),
            ("other", h[~h.two]),
        ]:
            if not len(b):
                continue
            jumps.append(
                dict(
                    site=site,
                    group=group,
                    changes=len(b),
                    paths=b.path.nunique(),
                    median_jump=b.jump.median(),
                    median_time=b.elapsed.median(),
                    coexist=b.coexist.sum(),
                    competing=b.competing.sum(),
                    Y_swap=b.Y_swap.sum(),
                    K_swap=b.K_swap.sum(),
                )
            )
    for table, v in [
        ("comparison", methods),
        ("terms", terms),
        ("signals", signs),
        ("switch", jumps),
    ]:
        save(PUBLIC / (table + ".csv"), pd.DataFrame(v))


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    summarize(build(*args), args[-1])
