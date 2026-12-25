"""Leave one site out of supervision. Disjoint sequences supply terrain within each site."""

from space2_project import (
    KEY,
    VARIANTS,
    DEV,
    WORK,
    OLD,
    PLAN,
    SOURCE,
    sha,
    dump,
    Path,
    ZipFile,
    sys,
    np,
    json,
    pd,
    manifest,
    PREFIX,
)
from space2_cloud import world
from space1_model import (
    FEATURES,
    fit,
    model,
    weights,
    predict,
    residual,
    joblib,
    threadpool_limits,
)
from space2_map import write


def targets(src):
    old = pd.read_pickle(OLD / "cv.pkl")
    assert (
        len(old) == 58946
        and set(old.site) == set(DEV)
        and not old.duplicated(KEY).any()
    )
    groups, parts = manifest(src)
    view = []
    with ZipFile(src / (PREFIX + ".zip")) as z:
        for seq, rr in groups.items():
            for r in rr:
                A, b = world(z, r)
                view.append((seq, int(r["frame_id"]), A, b))
    loc = pd.DataFrame(view, columns=["seq", "frame", "A", "b"])
    w = old[["seq", "frame"]].merge(loc, validate="many_to_one", how="left")
    assert w[["seq", "frame"]].equals(old[["seq", "frame"]])
    xy = np.einsum(
        "nij,nj->ni", np.stack(w.A), old[["X", "Y", "Z"]].to_numpy()
    ) + np.stack(w.b)
    old["tx"], old["ty"] = xy[:, :2].T
    return old


def data(old, role):
    rec = json.loads((WORK / "features.json").read_bytes())
    assert rec["maps"] == sha(WORK / "maps.json")
    path = WORK / f"input_{role}.pkl"
    assert rec["files"][role] == sha(path)
    x = pd.read_pickle(path)
    t = old[KEY + ["tx", "ty"]].merge(x, on=KEY, how="left", validate="one_to_one")
    assert len(t) == 58946 and len(x) == 70232 and t[KEY].equals(old[KEY])
    assert np.allclose(
        t[["u", "v", "h", "w", "overlap"]], old[["u", "v", "h", "w", "overlap"]]
    )
    t["ex"] = t.bx - t.tx
    t["ey"] = t.by - t.ty
    t["target"] = -(t.ex * t.dx + t.ey * t.dy) / (t.dx * t.dx + t.dy * t.dy)
    return t


def band(x):
    return np.searchsorted([60.0, 110.0], x, side="right")


def quant(r, w=None):
    x = np.asarray(r)
    idx = x.argsort()
    w = np.ones(len(x)) if w is None else np.asarray(w)
    return float(x[idx[np.searchsorted(np.cumsum(w[idx]), 0.9 * w.sum())]])


def factors(fold):
    y = fold.ratio
    q1 = quant(y, weights(fold, False))
    siteq = fold.groupby("site").ratio.agg(quant)
    q2 = float(siteq.max())
    groups = []
    support = []
    for k in range(3):
        v = fold[fold.band == k].groupby("site").ratio
        n = v.size().reindex(siteq.index, fill_value=0).min()
        groups.append(float(v.agg(quant).max()) if n >= 100 else q2)
        support.append(int(n))
    return dict(pooled=q1, worst=q2, bands=groups, min_counts=support)


def radius(q, x, F):
    r = np.maximum(0.1, q)
    return np.column_stack(
        [r, r * F["pooled"], r * F["worst"], r * np.array(F["bands"])[band(x)]]
    )


class Nested:
    def __init__(self, t, role):
        self.t = t
        self.role = role
        self.pos = {}
        self.rad = {}

    def position(self, train):
        train = tuple(sorted(train))
        assert train and set(train) < set(DEV)
        if train not in self.pos:
            if self.role == "H" and len(train) == 3:
                (held,) = set(DEV) - set(train)
                self.pos[train] = joblib.load(OLD / f"fold_{held}.joblib")["h"]
            else:
                self.pos[train] = fit(self.t[self.t.site.isin(train)], FEATURES)
        return self.pos[train]

    def raw_radius(self, train):
        train = tuple(sorted(train))
        if train not in self.rad:
            if self.role == "H" and len(train) == 3:
                (held,) = set(DEV) - set(train)
                self.rad[train] = joblib.load(OLD / f"fold_{held}.joblib")["q"]
            else:
                a = self.t[self.t.site.isin(train)]
                cross = pd.Series(np.nan, index=a.index)
                for held in train:
                    h = a[a.site == held]
                    m = self.position(set(train) - {held})
                    cross.loc[h.index] = residual(predict(m, h, FEATURES), h)
                assert cross.notna().all() and set(a.site) == set(train)
                self.rad[train] = model(True).fit(
                    a[FEATURES].astype(float), cross, sample_weight=weights(a, False)
                )
        return self.rad[train]

    def score(self, train, held):
        assert held not in train and len(train) >= 2
        h = self.t[self.t.site == held]
        est = predict(self.position(train), h, FEATURES)
        q = self.raw_radius(train).predict(h[FEATURES].astype(float))
        return residual(est, h), np.maximum(0.1, q), est

    def calibrate(self, train):
        pieces = []
        for held in sorted(train):
            err, q, _ = self.score(set(train) - {held}, held)
            v = self.t[self.t.site == held][["site", "dist"]].copy()
            v["ratio"] = err / q
            v["band"] = band(v.dist)
            pieces.append(v)
        folds = pd.concat(pieces)
        assert set(folds.site) == set(train) and not folds.index.duplicated().any()
        return factors(folds)


def run(src):
    old = targets(src)
    meta = json.loads(SOURCE.read_bytes())
    assert meta["development"] == json.loads((OLD / "folds.json").read_bytes())
    assert meta["planes"] == sha(OLD / "planes.json")
    out = old[KEY + ["obj", "kind", "X", "tx", "ty", "B", "H", "H_delta"]].copy()
    out["B_x"] = out.tx + old.ex
    out["B_y"] = out.ty + old.ey
    out["H_x"] = out.B_x + old.H_delta * old.dx
    out["H_y"] = out.B_y + old.H_delta * old.dy
    receipt = {}
    numbers = []
    for role in ["H", *VARIANTS]:
        t = old if role == "H" else data(old, role)
        if role != "H":
            out[role + "_fix"] = residual(0, t)
            out[role + "_move"] = residual(old.H_delta, t)
        if role == "S":
            for c in ["part", "direct", "local_mass", "dz_surface"]:
                out[c] = t[c]
        folds = Nested(t, role)
        for held in DEV:
            train = sorted(set(DEV) - {held})
            assert train == meta["development"]["folds"][held]["training"]
            h = t[t.site == held]
            key = role + "_" + held
            info = dict(train=train, n=len(h))
            if role in ("S", "H"):
                err, q, delta = folds.score(train, held)
                F = folds.calibrate(train)
                info["calibration"] = F
                mat = radius(q, h.dist, F)
                for k in range(4):
                    out.loc[h.index, f"{role}_Q{k}"] = mat[:, k]
                out.loc[h.index, role + "_dist"] = h.dist
                if role == "H":
                    assert np.allclose(err, h.H, atol=1e-8) and np.allclose(
                        q, h.radius, atol=1e-8
                    )
            else:
                delta = predict(folds.position(train), h, FEATURES)
                err = residual(delta, h)
            if role != "H":
                out.loc[h.index, role] = err
                out.loc[h.index, role + "_delta"] = delta
                for axis in ["x", "y"]:
                    out.loc[h.index, role + "_" + axis] = (
                        h["b" + axis] + h["d" + axis] * delta
                    )
            receipt[key] = info
            if role != "H":
                joblib.dump(
                    dict(
                        m=folds.position(train),
                        q=folds.raw_radius(train) if role == "S" else None,
                    ),
                    WORK / (key + ".joblib"),
                )
            numbers.append(
                dict(
                    role=role,
                    site=held,
                    mean=err.mean(),
                    tail=err.quantile(0.9),
                    far120=err[old.loc[h.index, "X"] >= 120].mean(),
                    over10=(err > 10).sum(),
                )
            )
            print(key, numbers[-1]["mean"], flush=True)
    assert out.notna().all().all()
    for m in ("B", "H", *VARIANTS):
        assert (
            np.max(
                abs(np.hypot(out[m + "_x"] - out.tx, out[m + "_y"] - out.ty) - out[m])
            )
            < 1e-6
        )
    out.to_pickle(WORK / "cv.pkl")
    dump(
        WORK / "fit.json",
        dict(folds=receipt, features=sha(WORK / "features.json"), plan=sha(PLAN)),
    )
    print(pd.DataFrame(numbers).round(4).to_string(index=False))


if __name__ == "__main__":
    with threadpool_limits(1):
        run(Path(sys.argv[1]))
