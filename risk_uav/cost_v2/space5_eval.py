"""Score every fixed pairing. Test the range assumption even for unmatched references."""

from space3_eval import (
    HERE,
    KEY,
    read,
    hashed,
    save,
    xy,
    norm,
    sites,
    bands,
    SCOPE,
    decision,
    evaluation,
    publish,
    pair,
    Path,
    pd,
    np,
    json,
    sys,
    guard,
)
from space5_fuse import PUBLIC, BOUND, METHODS, CORE, centers


def constraints(d, q, fold):
    names = ["K", "G", "T", "J", "Jm", "H", "R", "TA"]
    ref = q[["site", "seq", "frame", "obj", "matched", "tx", "ty"]].merge(
        centers(), on=["seq", "frame"], how="left", validate="many_to_one"
    )
    assert ref.obj.equals(q.obj) and ref.notna().all().all()
    ref["radius"] = np.hypot(ref.tx - ref.cx, ref.ty - ref.cy)
    rows = []
    for site, g in d.groupby("site"):
        c = g[["cx", "cy"]].to_numpy()
        h = ref[ref.site == site]
        p = q[(q.site == site) & q.matched]
        center = p[["cx", "cy"]].to_numpy()
        truth = p[["tx", "ty"]].to_numpy()
        for m, b, extra in [(m, m + "B", 1) for m in names] + [("K", "K110", 1.1)]:
            radius = fold[site]["limit"] * extra
            changed = norm(xy(g, m) - c) > radius + 1e-7
            eligible = norm(truth - center) <= radius
            shift = norm(xy(p, m) - xy(p, b))
            active = shift > 1e-7
            new = p[b].to_numpy()
            old = p[m].to_numpy()
            # Pythagorean inequality for projections of positions onto convex balls
            gap = old**2 - new**2 - shift**2
            assert gap[eligible].min() >= -1e-5
            rows.append(
                dict(
                    site=site,
                    method=b,
                    source=m,
                    limit=radius,
                    n_pred=len(g),
                    n_ref=len(h),
                    n_pair=len(p),
                    outside_ref=(h.radius > radius).sum(),
                    outside_pairs=(~eligible).sum(),
                    trigger=changed.sum(),
                    paired=active.sum(),
                    active_outside=(active & ~eligible).sum(),
                    better=(new < old - 1e-7).sum(),
                    worse=(new > old + 1e-7).sum(),
                    fixed=((new <= 10) & (old > 10)).sum(),
                    fresh=((new > 10) & (old <= 10)).sum(),
                    before=(old > 10).sum(),
                    after=(new > 10).sum(),
                    max_shift=shift.max(),
                    moved=np.sum(shift),
                    sq_reduction=np.sum(old[eligible] ** 2 - new[eligible] ** 2),
                    sq_moved=np.sum(shift[eligible] ** 2),
                )
            )
    return pd.DataFrame(rows)


def fusion(q):
    rows = []
    a = q[q.matched]
    old = pd.read_pickle(HERE.parents[1] / "private_review/space1/cv.pkl")
    a = a.merge(
        old[KEY + ["dx", "dy", "sens"]], on=KEY, how="left", validate="one_to_one"
    )
    for site, v in sites(a):
        for b, g in bands(v, SCOPE):
            for name, x in [
                ("all", g),
                ("none", g[g.local_mass == 0]),
                ("stable", g[g.local_mass > 0]),
            ]:
                if not len(x):
                    continue
                axis = -x[["dx", "dy"]].to_numpy() / x.sens.to_numpy()[:, None]
                for m in ["TA", "J", "Y", "K", "KB", "G", "GB"]:
                    e = xy(x, m) - x[["tx", "ty"]].to_numpy()
                    dot = np.sum(axis * e, axis=1)
                    rows.append(
                        dict(
                            method=m,
                            site=site,
                            band=b,
                            stable=name,
                            n=len(x),
                            alpha=x.alpha.mean(),
                            mean=x[m].mean(),
                            over=(x[m] > 10).sum(),
                            hit=(x[m] <= 2).sum(),
                            signed=dot.mean(),
                            negative=(dot < 0).sum(),
                            across=abs(
                                e[:, 1] * axis[:, 0] - e[:, 0] * axis[:, 1]
                            ).mean(),
                        )
                    )
    return pd.DataFrame(rows)


def run(prior, out):
    guard(out)
    p = PUBLIC / "solver.json"
    receipt = json.loads(p.read_bytes())
    assert hashed(out / "positions.csv") == receipt["positions"]
    d = read(out / "positions.csv")
    q = pair(d, prior, METHODS)
    save(out / "observations.csv", q)
    t = evaluation(q, d, METHODS, "T", CORE + ["TB", "JB", "K110", "Kpre"])
    t["constraints"] = constraints(d, q, receipt["domain"])
    t["fusion"] = fusion(q)
    bases = ["H", "R", "T", "TA", "J", "Jm"]
    secondary = {b: decision(t, "KB", b) for b in bases + [m + "B" for m in bases]}
    publish(
        t,
        PUBLIC,
        dict(
            solver=hashed(p),
            primary="K",
            baseline="T",
            secondary=secondary,
            references=hashed(prior / "observations.csv"),
            decision={b: decision(t, "K", b) for b in bases},
        ),
    )
    print("Bounded", secondary)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
