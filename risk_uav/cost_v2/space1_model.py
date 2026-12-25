"""Each outer test site is excluded from fitting, including the empirical radius model."""

from space1_front import WORK, HERE, DEV, sha, save, json
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as Boost
import sklearn
from threadpoolctl import threadpool_limits
import joblib

SMALL = ["dist", "sens", "perpx", "sidepx"]
FEATURES = SMALL + [
    "bearing",
    "ph",
    "pw",
    "h",
    "w",
    "aspect",
    "margin",
    "edge",
    "overlap",
]
METHODS = ["G", "Z0", "B", "C", "S", "H"]


def model(q=False):
    return Boost(
        loss="quantile" if q else "absolute_error",
        quantile=0.9 if q else None,
        max_iter=100,
        learning_rate=0.07,
        max_leaf_nodes=15,
        min_samples_leaf=100,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=251,
    )


def weights(t, project=True):
    v = t.sens if project else pd.Series(1.0, index=t.index)
    a = v / v.groupby(t.site).transform("sum")
    return (a / a.mean()).to_numpy()


def fit(t, cols):
    x = t[cols].astype(float)
    return model().fit(x, t.target, sample_weight=weights(t))


def median(t):
    w = weights(t)
    j = np.argsort(t.target.to_numpy())
    return float(t.target.to_numpy()[j][np.searchsorted(np.cumsum(w[j]), w.sum() / 2)])


def predict(m, t, cols):
    return np.clip(m.predict(t[cols].astype(float)), -0.8, 1.4)


def residual(delta, t):
    return np.hypot(t.ex + delta * t.dx, t.ey + delta * t.dy)


def run():
    stamp = json.loads((WORK / "pair.json").read_bytes())
    assert stamp["design"] == sha(HERE / "SPACE1_PLAN.md")
    a = pd.read_pickle(WORK / "paired.pkl")
    a = a[a.ok].copy().reset_index(drop=True)
    assert set(a.site) == set(DEV)
    assert np.isfinite(a[FEATURES + ["target"]].to_numpy(dtype=float)).all()
    a["weight"] = 0.0
    cache = {}
    provenance = {}
    for site in DEV:
        train = a[a.site != site]
        test = a[a.site == site]
        training_sites = sorted(train.site.unique())
        assert set(training_sites).isdisjoint(test.site)
        hm = fit(train, FEATURES)
        sm = fit(train, SMALL)
        c = np.clip(median(train), -0.8, 1.4)
        shifts = dict(C=c, S=predict(sm, test, SMALL), H=predict(hm, test, FEATURES))
        for name, y in shifts.items():
            a.loc[test.index, name] = residual(y, test)
            a.loc[test.index, name + "_delta"] = y
        cross = pd.Series(np.nan, index=train.index)
        for inner in training_sites:
            z = train[train.site == inner]
            fitpart = train[train.site != inner]
            key = tuple(sorted(fitpart.site.unique()))
            assert len(key) == 2 and inner not in key and site not in key
            if key not in cache:
                cache[key] = fit(fitpart, FEATURES)
            cross.loc[z.index] = residual(predict(cache[key], z, FEATURES), z)
        assert cross.notna().all()
        qm = model(True).fit(
            train[FEATURES].astype(float), cross, sample_weight=weights(train, False)
        )
        pred = qm.predict(test[FEATURES].astype(float))
        a.loc[test.index, "radius"] = np.maximum(0, pred)
        a.loc[test.index, "weight"] += 1
        joblib.dump(dict(h=hm, s=sm, c=c, q=qm), WORK / f"fold_{site}.joblib")
        provenance[site] = dict(
            training=training_sites,
            ntrain=len(train),
            ntest=len(test),
            constant=float(c),
            inner_n=len(cross),
        )
        print(
            site,
            "train",
            len(train),
            "held development",
            len(test),
            a.loc[test.index, METHODS].mean().round(4).to_dict(),
            flush=True,
        )
    assert (a.weight == 1).all() and np.isfinite(a[METHODS + ["radius"]]).all().all()
    assert (a.H + 1e-6 >= a.across).all()
    a.to_pickle(WORK / "cv.pkl")
    save(
        WORK / "folds.json",
        json.dumps(
            dict(folds=provenance, features=FEATURES, sklearn=sklearn.__version__),
            sort_keys=True,
        ).encode(),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run()
