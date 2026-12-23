"""Exploratory matched second-page models. Only the first-page inputs vary."""

from argparse import ArgumentParser
from pathlib import Path
from scipy.stats import spearmanr
from threadpoolctl import threadpool_limits
from effort_model import history, previous, features, model, STATIC, AFTER
from effort_observed import verify
from effort_freeze import np, pd, require, frozen, write


VARIANTS = {
    "static_second": [],
    "plus_time": AFTER[:1],
    "plus_status": AFTER[1:],
    "both": AFTER,
}


def compare(train, test):
    require(set(train.seq).isdisjoint(test.seq), "Repeated video")
    require("seconds" not in test, "Future response included")
    source = train[train.second.eq(1)]
    out = test[test.second.eq(1)][["seq", "item"]].reset_index(drop=True).copy()
    d = pd.concat([source, test[test.second.eq(1)]], ignore_index=True)
    fit = d.index < len(source)
    with threadpool_limits(limits=1):
        for key, added in VARIANTS.items():
            out[key], out[key + "_slow"] = model(d, fit, ~fit, STATIC + added)
    return out


def measures(split, a):
    y = a.seconds
    before = (a.static_second - y).abs()
    rows = []
    for key in VARIANTS:
        x = a[key]
        err = (x - y).abs()
        delta = err - before
        per_video = delta.groupby(a.seq).mean()
        rows.append(
            dict(
                split=split,
                model=key,
                n=len(y),
                videos=len(per_video),
                mae=err.mean(),
                mae_change=delta.mean(),
                macro_mae=err.groupby(a.seq).mean().mean(),
                pages_improved=delta.lt(-1e-9).sum(),
                videos_improved=per_video.lt(-1e-9).sum(),
                rho=spearmanr(x, y).statistic,
                brier=((a[key + "_slow"] - y.ge(6).astype(float)) ** 2).mean(),
            )
        )
    return pd.DataFrame(rows)


def summarize(base, answers=None):
    old = history(base)

    def score(mask):
        data = old[mask]
        a = compare(old[~mask], data.drop(columns="seconds"))
        a["seconds"] = data[data.second.eq(1)].seconds.to_numpy()
        return a

    if answers is None:
        cv = pd.concat(
            [score(old.seq.eq(s)) for s in old.seq.unique()], ignore_index=True
        )
        return dict(
            ablation=pd.concat(
                [
                    measures("leave_video_out", cv),
                    measures("forward", score(old.node.eq(20))),
                ],
                ignore_index=True,
            )
        )
    v, g = verify(base, base / "node21-review.html", answers)
    first = v.copy()
    for r in g.itertuples():
        k = first.pair.eq(r.pair) & first.position.eq(1)
        first.loc[k, "active"] = r.committed
        first.loc[k, "valid"] = r.initial
    x = previous(features(base, frozen(base), v), first)
    a = compare(old, x)
    a["seconds"] = v[v.position.eq(2)].active.to_numpy() / 1000
    return dict(ablation=measures("held_out", a))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    p.add_argument("--answers", type=Path)
    args = p.parse_args()
    write(summarize(args.base, args.answers), args.out)
