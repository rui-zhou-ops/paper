"""Direct-success models trained only on earlier batches. No access to node 22 annotations."""

from pathlib import Path
from argparse import ArgumentParser
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits
from proximal_history import view, raw, KEY, PAIR, EVENT, OLD, require, np, pd
from proximal_freeze import seal
from paths_opt import packing, prepare

ANCHOR = "count size edge crowd near conf anchor rel det span".split()
BASE = "score gap calibrated_p calibrated_identity calibrated_known aux conflict motion_error colour_lab type_diff shape_diff pattern_diff".split()
LOCAL = [a + "_" + k for a in ("new", "old") for k in ANCHOR]
POINT = "coverage hit margin residual relative fb".split()
RIVALS = ["in_score", "out_score", "in_hit", "out_hit", "in_n", "out_n"]
VARIANTS = dict(
    static=BASE,
    local=BASE + LOCAL,
    points=BASE + LOCAL + POINT,
    joint=BASE + LOCAL + POINT + RIVALS,
)
METHODS = tuple(VARIANTS) + ("simple_cal", "fixed_cal", "joint_strict", "joint_volume")
MAIN = "joint"


def predictors(t):
    x = raw(t)
    for prefix, key in [("in", EVENT), ("out", ["seq", "old"])]:
        for col in ["score", "hit"]:
            # Compare with the strongest other eligible edge sharing a slot.
            v = x[x.eligible].sort_values(col, ascending=False)
            v = v.assign(rank=v.groupby(key).cumcount())
            best = v[v["rank"] == 0].set_index(key)[col]
            alt = v[v["rank"] == 1].set_index(key)[col]
            ix = x.set_index(key).index
            z = best.reindex(ix, fill_value=0).to_numpy()
            w = alt.reindex(ix, fill_value=0).to_numpy()
            x[prefix + "_" + col] = x[col] - np.where(x[col] == z, w, z)
        x[prefix + "_n"] = x.groupby(key).eligible.transform("sum")
    for label, method in [("simple_cal", "score"), ("fixed_cal", "fixed2")]:
        x[label] = x.set_index(PAIR).index.isin(
            t["automatic"].query("method==@method").set_index(PAIR).index
        )
    require(np.isfinite(x[VARIANTS[MAIN]].to_numpy(float)).all(), "Incomplete inputs")
    return x


def load(base, idx):
    t = view(base, idx)
    x = predictors(t)
    a = t["anchors"].copy()
    if idx in OLD:
        x = x.merge(
            pd.read_csv(base / "history" / f"y{idx}.csv"),
            on=PAIR,
            validate="one_to_one",
        )
        a = a.merge(
            pd.read_csv(base / "history" / f"a{idx}.csv"), on=KEY, validate="one_to_one"
        )
    require(len(x) == len(t["attributes"]) and len(a) == len(t["anchors"]), "Lost rows")
    return t, x, a


def score(train, anchors, test, a):
    require(
        not set(train.seq) & set(test.seq) and not set(anchors.seq) & set(a.seq),
        "Leaked scenes",
    )
    require("audit" not in test and "matched" not in a, "Test reference leakage")
    loc = make_pipeline(StandardScaler(), LogisticRegression(C=0.2, max_iter=1500))
    loc.fit(anchors[ANCHOR], anchors.matched)
    predictions = a[KEY].copy()
    predictions["match_p"] = loc.predict_proba(a[ANCHOR])[:, 1]
    x = test[PAIR + ["eligible", "simple_cal", "fixed_cal"]].copy()
    target = train[train.eligible]
    for key, cols in VARIANTS.items():
        clf = HistGradientBoostingClassifier(
            max_iter=100,
            learning_rate=0.075,
            max_leaf_nodes=9,
            l2_regularization=2,
            min_samples_leaf=15,
            random_state=2201,
            early_stopping=False,
        )
        clf.fit(target[cols], target.direct)
        x[key] = 0.0
        x.loc[x.eligible, key] = clf.predict_proba(test.loc[x.eligible, cols])[:, 1]
    return x, predictions


def assign(t, x):
    all_rows = []
    for name in METHODS:
        model = name if name in VARIANTS else "joint"
        g = prepare(x[PAIR].assign(p=x[model], bad=1 - x[model]), t["spans"])
        ok = x.eligible.copy()
        if name in ["simple_cal", "fixed_cal"]:
            ok &= x[name]
        # Full, competing paths are blocked when both pieces have strong support.
        ok &= g.bridge.lt(0.50)
        g = g[ok & g.p.ge(0.50)].copy() if name != "joint_volume" else g[ok].copy()
        for s, d in g.groupby("seq"):
            cap = 0
            budget = 0.05 if name == "joint_strict" else 0.10
            slots = [[("head", r.new), ("tail", r.old)] for r in d.itertuples()]
            gain = 1 + d.p.to_numpy() / (len(d) + 1)
            cost = 1 - d.p.to_numpy() - budget
            if name == "joint_volume":
                cap = len(t["automatic"].query("seq==@s and method=='fixed2'"))
                cost = np.ones(len(d))
            ids = packing(slots, cost, cap, gain)
            pick = d.iloc[ids]
            require(
                not pick.new.duplicated().any() and not pick.old.duplicated().any(),
                "Repeated slot",
            )
            require(
                not len(pick)
                or name == "joint_volume"
                or 1 - pick.p.mean() <= budget + 1e-7,
                "Risk cap",
            )
            if len(pick):
                all_rows.append(pick[PAIR + ["p", "bridge"]].assign(method=name))
    return (
        pd.concat(all_rows, ignore_index=True)
        if all_rows
        else pd.DataFrame(columns=PAIR + ["p", "bridge", "method"])
    )


def predict(cohorts, testid):
    t, x, a = cohorts[testid]
    fit = [v for v in OLD if v != testid]
    u = pd.concat([cohorts[i][1] for i in fit], ignore_index=True)
    w = pd.concat([cohorts[i][2] for i in fit], ignore_index=True)
    probs, loc = score(
        u,
        w,
        x.drop(columns=["audit", "skipped", "direct"], errors="ignore"),
        a[KEY + ANCHOR],
    )
    return dict(probs=probs, loc=loc, choices=assign(t, probs))


def run(base, out):
    with threadpool_limits(limits=1):
        c = {i: load(base, i) for i in [*OLD, 22]}
        for i in c:
            preds = predict(c, i)
            seal(preds, out / f"node{i}")
            print(i, preds["choices"].groupby("method").size().to_dict(), flush=True)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    run(a.base, a.out)
