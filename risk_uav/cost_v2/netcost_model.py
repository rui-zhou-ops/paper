"""Batch-disjoint inner predictions for calibration and outer predictions for scoring."""

from functools import lru_cache
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression, Ridge, GammaRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scipy.special import logit
from netcost_data import BATCHES, CONTEXT, TIME, PAIR, pd, np, require
from proximal_model import VARIANTS

CALIBRATORS = ("raw", "platt", "scene")
CLOCKS = ("mean", "median", "cell", "ridge", "smear", "gamma")


def inputs(v):
    return v[
        list(
            dict.fromkeys(
                [
                    *PAIR,
                    "eligible",
                    "simple_cal",
                    "fixed_cal",
                    *TIME,
                    *CONTEXT,
                    *VARIANTS["joint"],
                ]
            )
        )
    ].copy()


def learner(train):
    d = train[train.eligible]
    return HistGradientBoostingClassifier(
        max_iter=100,
        learning_rate=0.075,
        max_leaf_nodes=9,
        l2_regularization=2,
        min_samples_leaf=15,
        random_state=2201,
        early_stopping=False,
    ).fit(d[VARIANTS["joint"]], d.direct)


def context(g, model):
    x = pd.DataFrame({"odds": logit(g.raw.clip(1e-5, 1 - 1e-5))}, index=g.index)
    if model == "scene":
        x[CONTEXT] = g[CONTEXT]
    return x


def fit_probabilities(train, test):
    require(
        "audit" not in test
        and "direct" not in test
        and not set(train.seq) & set(test.seq),
        "Calibration leakage",
    )
    out = test.copy()
    # The raw score is trained for direct support only.
    for model in ["platt", "scene"]:
        for target in ("strict_ok", "direct"):
            clf = make_pipeline(
                StandardScaler(), LogisticRegression(C=0.2, max_iter=2000)
            )
            clf.fit(context(train, model), train[target])
            out[model + "_" + target] = clf.predict_proba(context(test, model))[:, 1]
        out[model] = np.minimum(out[model + "_direct"], out[model + "_strict_ok"])
    return out


def nested(data):
    @lru_cache(None)
    def fit(ids):
        return learner(pd.concat([data[j][1] for j in ids], ignore_index=True))

    def predict(ids, j):
        v = data[j][1]
        x = inputs(v[v.eligible])
        require(
            j not in ids and not any(set(x.seq) & set(data[k][1].seq) for k in ids),
            "Model leakage",
        )
        x["raw"] = fit(ids).predict_proba(x[VARIANTS["joint"]])[:, 1]
        return x

    for i in BATCHES:
        fit_ids = tuple(k for k in BATCHES if k != i)
        train = []
        for j in fit_ids:
            inner = predict(tuple(k for k in fit_ids if k != j), j)
            y = data[j][1]
            train.append(inner.join(y[["direct", "strict_ok"]], validate="one_to_one"))
        u = pd.concat(train, ignore_index=True)
        x = predict(fit_ids, i)
        if i == 22:
            np.testing.assert_allclose(
                x.raw, data[i][1].loc[x.index, "joint"], atol=1e-8
            )
        yield i, fit_probabilities(u, x)


def clocks(train, test):
    require(
        "seconds" not in test and not set(train.seq) & set(test.seq), "Time leakage"
    )
    y = train.seconds
    d = test[PAIR].copy()
    d["mean"] = y.mean()
    d["median"] = y.median()
    cells = train.groupby(["short", train.score.ge(0.25)]).seconds.mean().to_dict()
    d["cell"] = [
        cells.get((r.short, r.score >= 0.25), y.mean()) for r in test.itertuples()
    ]
    r = make_pipeline(StandardScaler(), Ridge(alpha=20)).fit(train[TIME], np.log(y))
    d["ridge"] = np.exp(r.predict(test[TIME]))
    d["smear"] = d.ridge * np.mean(y / np.exp(r.predict(train[TIME])))
    gm = make_pipeline(StandardScaler(), GammaRegressor(alpha=1, max_iter=1000)).fit(
        train[TIME], y
    )
    d["gamma"] = gm.predict(test[TIME])
    return d


def cost_models(history, i, test):
    train = history[history.node != i]
    testtime = history[history.node == i]
    pred = clocks(train, test)
    if testtime.empty:
        return pred, None
    obs = testtime[PAIR + ["seconds", "round"]].merge(
        pred, on=PAIR, validate="one_to_one"
    )
    require(len(obs) == len(testtime), "Missing held-out timings")
    return pred, obs.assign(node=i)


def time_scores(o):
    rows = []
    for group, v in [("all", o), *o.groupby("node"), *o.groupby("seq")]:
        for model in CLOCKS:
            err = v[model] - v.seconds
            slow = v.seconds.ge(6)
            rows.append(
                dict(
                    held=group,
                    model=model,
                    n=len(v),
                    actual=v.seconds.sum(),
                    estimate=v[model].sum(),
                    mae=abs(err).mean(),
                    rmse=np.sqrt(np.mean(err**2)),
                    bias=err.sum(),
                    slow=slow.sum(),
                    slow_missed=(slow & v[model].lt(6)).sum(),
                    scenes=v.seq.nunique(),
                    over_budget=err.groupby(v.seq).sum().lt(0).sum(),
                )
            )
    return pd.DataFrame(rows)
