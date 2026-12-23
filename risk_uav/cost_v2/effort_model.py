"""Task-level time forecasts from observed link pages only, without current labels."""

from argparse import ArgumentParser
from pathlib import Path
from scipy.stats import spearmanr
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits
from effort_freeze import pd, np, require, write
import reliability_observed as n19
import multiframe_observed as n20
from multiframe_freeze import frozen as frozen20
from unify_overlap import tracks

STATIC = [
    "head_n",
    "tail_n",
    "gap",
    "log_size",
    "localization",
    "attributes",
    "conflict",
    "appearance",
    "motion",
    "crowding",
    "same",
    "known",
    "progress",
    "second",
    "assigned",
]
AFTER = ["first_log", "first_nonvehicle", "first_weak"]
MODELS = ["mean", "median", "cell", "ridge", "updated"]


def features(base, t, v):
    # Inputs restricted to track geometry, prior predictions, display order and assigned interface.
    x = t["attributes"].set_index(["seq", "new", "old"])
    sizes = t["attributes"].groupby(["seq", "new"]).size()
    box = t["boxes"].sort_values("t").groupby(["seq", "track"])
    rel = {k: (d.reliable.iloc[:5].mean(), d.reliable.iloc[-5:].mean()) for k, d in box}
    by = {s: tracks(base / "front" / s)[0] for s in v.seq.unique()}
    rows = []
    for r in v.itertuples():
        s, i, j = r.seq, r.target, r.other
        a, b = by[s][i], by[s][j]
        u = x.loc[s, i, j]
        width = np.mean(
            [
                np.sqrt(np.prod(g[f][2:]))
                for g, fs in [(a, sorted(a)[:5]), (b, sorted(b)[-5:])]
                for f in fs
            ]
        )
        rows.append(
            dict(
                seq=s,
                item=r.item,
                head_n=min(5, len(a)),
                tail_n=min(5, len(b)),
                gap=np.log1p(max(0, min(a) - max(b) - 1)),
                log_size=np.log(width),
                localization=min(rel[s, i][0], rel[s, j][1]),
                attributes=(
                    u.type_diff
                    + float(u.shape_diff)
                    + float(u.pattern_diff)
                    + float(u.colour_diff)
                )
                / 4,
                conflict=float(u.conflict),
                appearance=min(float(u.colour_lab), 100),
                motion=min(float(u.motion_error), 5),
                crowding=np.log1p(sizes.loc[s, i]),
                same=u.calibrated_p,
                known=u.calibrated_known,
                progress=(r.item - 0.5) / v.item.max(),
                second=int(r.position == 2),
                assigned=int(r.position == 2 and r.ui == "reuse"),
            )
        )
    data = pd.DataFrame(rows)
    require(np.isfinite(data[STATIC]).all(axis=None), "Missing model feature")
    return data


def previous(data, v):
    first = v.set_index("item")
    data = data.copy()
    for col in AFTER:
        data[col] = 0.0
    for idx, r in data.iterrows():
        if r.second:
            z = first.loc[r["item"] - 1]
            require(z.position == 1 and z.seq == r.seq, "Missing prior page")
            data.loc[idx, AFTER] = [
                np.log(z.active / 1000),
                float(z.valid == "other"),
                float(z.valid in ("uncertain", "shift")),
            ]
    return data


def history(base):
    result = []
    for node, mod, loader in [(19, n19, n19.frozen), (20, n20, frozen20)]:
        root = base.parent / f"node{node}"
        v = mod.verify(
            root, root / f"node{node}-review.html", root / f"node{node}-review.json"
        )
        a = previous(features(root, loader(root), v[v.focus.eq(0)]), v)
        a["progress"] = (a["item"] - 0.5) / len(v)
        a["node"] = node
        a["seconds"] = a["item"].map(v.set_index("item").active) / 1000
        result.append(a)
    d = pd.concat(result, ignore_index=True)
    require(
        len(d) == 76 and d.seconds.gt(0).all() and d.seq.nunique() == 12,
        "Unexpected real history",
    )
    return d


def model(data, train, test, cols):
    x = data.loc[train, cols]
    y = data.loc[train, "seconds"]
    u = data.loc[test, cols]
    reg = make_pipeline(StandardScaler(), Ridge(alpha=20)).fit(x, np.log(y))
    slow = make_pipeline(
        StandardScaler(), LogisticRegression(C=0.05, max_iter=2000)
    ).fit(x, y.ge(6))
    return np.exp(reg.predict(u)), slow.predict_proba(u)[:, 1]


def forecast(train, test, *, online=True):
    require(set(train.seq).isdisjoint(test.seq), "Overlapping videos")
    require("seconds" not in test, "Future times passed to forecaster")
    n = len(train)
    d = pd.concat([train, test], ignore_index=True)
    is_train = d.index < n
    out = test[["seq", "item", "second", "assigned"]].reset_index(drop=True).copy()
    y = train.seconds
    slow = y.ge(6).mean()
    for m in ("mean", "median"):
        out[m] = getattr(y, m)()
        out[m + "_slow"] = slow
    cell = train.groupby(["second", "assigned"]).seconds
    times = cell.median().to_dict()
    probs = cell.agg(lambda v: v.ge(6).mean()).to_dict()
    keys = list(zip(out.second, out.assigned))
    out["cell"] = [times.get(k, y.median()) for k in keys]
    out["cell_slow"] = [probs.get(k, slow) for k in keys]
    with threadpool_limits(limits=1):
        out["ridge"], out["ridge_slow"] = model(d, is_train, ~is_train, STATIC)
        if online:
            out["updated"] = out.ridge
            out["updated_slow"] = out.ridge_slow
            if out.second.any():
                a, b = model(
                    d,
                    is_train & d.second.eq(1),
                    ~is_train & d.second.eq(1),
                    STATIC + AFTER,
                )
                out.loc[out.second.eq(1), "updated"] = a
                out.loc[out.second.eq(1), "updated_slow"] = b
    return out


def metrics(d, split):
    rows = []
    for scope, g in [
        ("all", d),
        ("first", d[d.second == 0]),
        ("second", d[d.second == 1]),
    ]:
        for m in MODELS:
            y = g.seconds
            x = g[m]
            p = g[m + "_slow"]
            rows.append(
                dict(
                    split=split,
                    scope=scope,
                    model=m,
                    n=len(y),
                    videos=g.seq.nunique(),
                    actual_s=y.sum(),
                    predicted_s=x.sum(),
                    mae=(x - y).abs().mean(),
                    rmse=np.sqrt(((x - y) ** 2).mean()),
                    bias=(x - y).mean(),
                    rho=(
                        spearmanr(x, y).statistic
                        if x.round(9).nunique() > 1 and y.nunique() > 1
                        else np.nan
                    ),
                    slow=y.ge(6).sum(),
                    brier=((p - y.ge(6).astype(float)) ** 2).mean(),
                )
            )
    return pd.DataFrame(rows)


def development(d):
    def score(test):
        a = forecast(d[~test], d[test].drop(columns="seconds"))
        return a.assign(seconds=d.loc[test, "seconds"].to_numpy())

    cv = pd.concat([score(d.seq.eq(s)) for s in d.seq.unique()], ignore_index=True)
    result = [metrics(cv, "leave_video_out"), metrics(score(d.node.eq(20)), "forward")]
    cohort = (
        d.assign(slow=d.seconds.ge(6))
        .groupby(["node", "second", "assigned"], as_index=False)
        .agg(
            n=("seconds", "size"),
            active_s=("seconds", "sum"),
            median_s=("seconds", "median"),
            slow=("slow", "sum"),
        )
    )
    return dict(development=pd.concat(result, ignore_index=True), history=cohort)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(development(history(a.base)), a.out)
