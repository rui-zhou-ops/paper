"""Quantile models with fully nested site exclusion and path calibration."""

from space6_nested import (
    DEV,
    KEY,
    HERE,
    LOCK,
    S2,
    PLAN,
    CACHE,
    PUBLIC,
    ALL,
    FEATURES,
    read,
    sha,
    hashed,
    save,
    xy,
    norm,
    name,
    splits,
    cache,
    Path,
    pd,
    np,
    json,
    sys,
    threadpool_limits,
)
from space1_model import model, weights
from space2_fit import factors, band, quant
from space3_motion import guard


def scored(v, ref):
    assert not set(["tx", "ty", "matched", "obj"]).intersection(v.columns)
    h = v.merge(ref[KEY + ["tx", "ty"]], on=KEY, how="inner", validate="one_to_one")
    e = xy(h, "G") - h[["tx", "ty"]].to_numpy()
    h["error"] = norm(e)
    h["direction"] = (e * xy(h, "axis")).sum(axis=1)
    return h


class Context:
    def __init__(self):
        self.meta = json.loads((PUBLIC / "nested.json").read_bytes())
        assert self.meta["plan"] == hashed(PLAN) and self.meta["lock"] == hashed(LOCK)
        self.ref = pd.read_pickle(S2 / "cv.pkl")[KEY + ["tx", "ty"]]
        self.pred = {}
        self.errors = {}
        self.raw = {}
        self.info = {}
        assert set(self.ref.site) == set(DEV) and len(self.ref) == 58946
        for n in (1, 2, 3):
            for train in splits(n):
                k = name(train)
                p = cache(train)
                assert sha(p) == self.meta["folds"][k]["sha"]
                t = pd.read_pickle(p)
                assert set(t.site) == set(DEV) - set(train) and set(train) == set(
                    self.meta["folds"][k]["train"]
                )
                assert not t.duplicated(KEY).any()
                self.pred[k] = t
                self.errors[k] = scored(
                    t, self.ref[self.ref.site.isin(t.site.unique())]
                )

    def cross(self, train, values):
        assert len(train) > 1
        chunks = []
        for site in sorted(train):
            fitted = set(train) - {site}
            t = values[name(fitted)]
            z = t[t.site == site]
            assert len(z) > 0 and set(z.site).isdisjoint(fitted)
            chunks.append(z)
        data = pd.concat(chunks, ignore_index=True)
        assert set(data.site) == set(train) and not data.duplicated(KEY).any()
        return data

    def learn(self):
        for n in [2, 3]:
            for train in splits(n):
                key = name(train)
                t = self.cross(train, self.errors)
                test = self.pred[key]
                assert set(t.site).isdisjoint(test.site)
                pred = test[
                    KEY + ["path", "dist", "G_x", "G_y", "axis_x", "axis_y"]
                ].copy()
                for cols, k in [(ALL, "raw"), (FEATURES, "basic")]:
                    m = model(True).fit(
                        t[cols].astype(float), t.error, sample_weight=weights(t, False)
                    )
                    pred[k] = np.maximum(0.1, m.predict(test[cols].astype(float)))
                self.raw[key] = pred
                self.info[key] = dict(
                    train=list(train),
                    predict=sorted(set(test.site)),
                    fit=len(t),
                    rows=len(test),
                    residual_source={s: name(set(train) - {s}) for s in train},
                )
                print(key, "quantile fit", len(t), flush=True)

    def calibrate(self, train):
        cross = self.cross(train, self.raw)
        h = scored(cross, self.ref[self.ref.site.isin(train)])
        assert set(h.site) == set(train)
        h["band"] = band(h.dist)
        h["ratio"] = h.error / h.raw
        f = factors(h)
        paths = h.groupby(["site", "path"], as_index=False).ratio.max()
        f["segment"] = float(paths.groupby("site").ratio.agg(quant).max())
        f["pair_counts"] = {s: int(n) for s, n in h.groupby("site").size().items()}
        f["path_counts"] = {s: int(n) for s, n in paths.groupby("site").size().items()}
        return f


def radii(a, d, q):
    q = np.asarray(q)
    return np.maximum(
        0.1,
        q[:, None]
        * np.column_stack(
            (
                np.ones(len(d)),
                np.full(len(d), a["pooled"]),
                np.full(len(d), a["worst"]),
                np.asarray(a["bands"])[band(d)],
                np.full(len(d), a["segment"]),
            )
        ),
    )


def run(fifth, out):
    guard(out)
    w = Context()
    w.learn()
    locks = {}
    d = read(
        fifth / "positions.csv",
        usecols=KEY
        + [
            "path",
            "stamp",
            "proxy",
            "H_Q1",
            "H_x",
            "H_y",
            "G_x",
            "G_y",
            "K_x",
            "K_y",
            "KB_x",
            "KB_y",
            "limit",
            "cx",
            "cy",
        ],
    )
    assert hashed(fifth / "positions.csv") == json.loads(LOCK.read_bytes())["positions"]
    for site in DEV:
        train = sorted(set(DEV) - {site})
        f = w.calibrate(train)
        locks[site] = dict(
            train=train,
            calibration=f,
            ratio_sources={s: name(set(train) - {s}) for s in train},
        )
        test = d[d.site == site]
        h = w.raw[name(train)]
        assert (
            h[KEY].equals(test[KEY]) and norm(xy(h, "G") - xy(test, "G")).max() < 1e-6
        )
        mat = radii(f, h.dist, h.raw)
        for i in range(5):
            d.loc[test.index, "G_E" + str(i)] = mat[:, i]
        d.loc[test.index, "G_basic"] = h.basic
        d.loc[test.index, "P_dist"] = h.dist
    d["G_scale"] = 2 * d.proxy
    d["K_old"] = d.H_Q1 + norm(xy(d, "H") - xy(d, "K"))
    for role in ("K", "KB"):
        delta = norm(xy(d, "G") - xy(d, role))
        for i in range(5):
            d[role + "_E" + str(i)] = d["G_E" + str(i)] + delta
    d["KB_cond"] = d.K_E3
    assert d.notna().all().all()
    save(out / "radii.csv", d)
    save(
        PUBLIC / "radius.json",
        dict(
            nested=hashed(PUBLIC / "nested.json"),
            inner=w.info,
            outer=locks,
            predictions=hashed(out / "radii.csv"),
        ),
    )
    print(
        {
            k: np.round(
                [v["calibration"][h] for h in ("pooled", "worst", "segment")], 3
            )
            for k, v in locks.items()
        }
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run(*map(Path, sys.argv[1:]))
