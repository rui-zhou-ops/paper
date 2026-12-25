"""Freeze proposal scores on all original detections before evaluating the ranking."""

from space8_bias import (
    Context,
    DEV,
    KEY,
    HERE,
    ALL,
    FEATURES,
    FEATURES32,
    name,
    weights,
    read,
    hashed,
    save,
    guard,
    xy,
    norm,
    Path,
    pd,
    np,
    json,
    sys,
    threadpool_limits,
)
from sklearn.ensemble import HistGradientBoostingClassifier

PUBLIC = HERE / "results/space11"
PLAN = HERE / "SPACE11_PLAN.md"
RADIUS = HERE / "results/space6/radius.json"
METHODS = ["C", "E3", "distance", "overlap", "motion", "basic", "window", "average"]
LEVELS = [1, 2, 5, 10, 20]


def run(six, out):
    guard(out)
    assert hashed(six / "radii.csv") == json.loads(RADIUS.read_bytes())["predictions"]
    d = read(
        six / "radii.csv", usecols=KEY + ["path", "K_E3", "G_x", "G_y", "K_x", "K_y"]
    )
    d["E3"] = d.K_E3
    assert len(d) == 70232 and set(d.site) == set(DEV)
    w = Context()
    meta = {}
    for held in DEV:
        train = sorted(set(DEV) - {held})
        test = w.pred[name(train)]
        z = w.cross(train, w.errors)
        assert test[KEY].equals(d.loc[d.site == held, KEY]) and set(z.site) == set(
            train
        )
        assert norm(xy(test, "G") - xy(d.loc[test.index], "G")).max() < 1.0e-6
        assert not set("kind X tx ty obj matched error".split()).intersection(
            test.columns
        )
        d.loc[test.index, "distance"] = test.dist
        d.loc[test.index, "overlap"] = test.overlap
        d.loc[test.index, "motion"] = test.obs_shift
        y = (z.error > 10.0).astype(int)
        for role, features in [("C", FEATURES32), ("basic", FEATURES)]:
            model = HistGradientBoostingClassifier(
                max_iter=100,
                learning_rate=0.07,
                max_leaf_nodes=15,
                min_samples_leaf=100,
                l2_regularization=1.0,
                early_stopping=False,
                random_state=251,
            )
            model.fit(z[features].astype(float), y, sample_weight=weights(z, False))
            d.loc[test.index, role] = model.predict_proba(test[features].astype(float))[
                :, 1
            ]
        meta[held] = dict(
            train=train,
            source={s: name(set(train) - {s}) for s in train},
            predict=len(test),
            fit=len(z),
            positive=int(y.sum()),
        )
        print(held, meta[held], flush=True)
    d["window"] = d.groupby("path").C.transform(
        lambda v: v.rolling(5, min_periods=1, center=True).max()
    )
    d["average"] = d.groupby("seq")[["C", "E3"]].rank(pct=True).mean(axis=1)
    assert d.notna().all().all()
    assert (
        d.seq.nunique() == 49
        and d.path.nunique() == 1627
        and not d.duplicated(KEY).any()
    )
    for m in METHODS:
        d[m + "_rank"] = (
            d.groupby("seq")[m].rank(method="first", ascending=False).astype(int)
        )
    save(out / "scores.csv", d)
    save(
        PUBLIC / "solver.json",
        dict(
            plan=hashed(PLAN),
            radius=hashed(RADIUS),
            features=FEATURES32,
            folds=meta,
            methods=METHODS,
            levels=LEVELS,
            scores=hashed(out / "scores.csv"),
        ),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run(*map(Path, sys.argv[1:]))
