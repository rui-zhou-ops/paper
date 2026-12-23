"""Descriptive robustness checks. No changes to the trial or the primary contrast."""

from argparse import ArgumentParser
from pathlib import Path
from effort_model import forecast, history, features, previous, MODELS
from effort_observed import verify, prediction
from effort_freeze import pd, np, require, frozen, write


def diagnostics(target, split):
    outcomes = []
    for scope, d in [
        ("all", target),
        ("first", target[target.second == 0]),
        ("second", target[target.second == 1]),
    ]:
        for name in MODELS:
            err = (d[name] - d.seconds).abs()
            base = (d.cell - d.seconds).abs()
            ag = err.groupby(d.seq).agg(["size", "mean", "sum"])
            omit = (err.sum() - ag["sum"]) / (len(err) - ag["size"])
            p = d[name + "_slow"]
            truth = d.seconds.ge(6)
            outcomes.append(
                dict(
                    split=split,
                    scope=scope,
                    model=name,
                    n=len(d),
                    videos=len(ag),
                    macro_mae=ag["mean"].mean(),
                    better_than_cell=int(
                        (ag["mean"] < base.groupby(d.seq).mean() - 1e-9).sum()
                    ),
                    omit_min=omit.min(),
                    omit_max=omit.max(),
                    slow=truth.sum(),
                    called_slow=p.ge(0.5).sum(),
                    true_slow=(p.ge(0.5) & truth).sum(),
                    false_slow=(p.ge(0.5) & ~truth).sum(),
                    slow_mae=err[truth].mean(),
                    quick_mae=err[~truth].mean(),
                    p90_error=err.quantile(0.9),
                    under_s=np.maximum(d.seconds - d[name], 0).sum(),
                )
            )
    return pd.DataFrame(outcomes)


def retrospective(base):
    d = history(base)

    def split(mask):
        a = forecast(d[~mask], d[mask].drop(columns="seconds"))
        return a.assign(seconds=d.loc[mask, "seconds"].to_numpy())

    cv = pd.concat([split(d.seq == s) for s in d.seq.unique()], ignore_index=True)
    return dict(
        robustness=pd.concat(
            [
                diagnostics(cv, "leave_video_out"),
                diagnostics(split(d.node == 20), "forward"),
            ],
            ignore_index=True,
        )
    )


def bookends(v, g):
    # Subsets are descriptive. Never replace the full intention-to-treat estimate.
    rows = []
    for name, x in [
        ("all", g),
        ("eligible", g[g.initial.eq("vehicle")]),
        ("early", g[g.pair <= 12]),
        ("late", g[g.pair > 12]),
        *g.groupby("kind"),
    ]:
        if min(x.reuse.sum(), (~x.reuse).sum()) < 2:
            continue
        y = x.second_ms / 1000
        first = x.committed / 1000
        a = x.reuse
        omit = []
        for i in x.index:
            keep = x.index != i
            omit.append(y[a & keep].mean() - y[~a & keep].mean())
        rows.append(
            dict(
                cohort=name,
                reuse=a.sum(),
                repeat=(~a).sum(),
                first_delta=first[a].mean() - first[~a].mean(),
                second_delta=y[a].mean() - y[~a].mean(),
                omit_min=min(omit),
                omit_max=max(omit),
                second_median_delta=y[a].median() - y[~a].median(),
            )
        )
    return pd.DataFrame(rows)


def summarize(base, page, answers):
    v, g = verify(base, page, answers)
    d = prediction(base, v, g)
    first = v.copy()
    for r in g.itertuples():
        k = first.pair.eq(r.pair) & first.position.eq(1)
        first.loc[k, "active"] = r.committed
        first.loc[k, "valid"] = r.initial
    x = previous(features(base, frozen(base), v), first)
    # Use the SAME reference interface when adjusting for initial difficulty.
    x["assigned"] = 0
    prior = forecast(history(base), x)
    z = g.reuse.to_numpy()
    out = []
    for key in ["ridge", "updated"]:
        baseline = prior.loc[prior.second.eq(1), key].to_numpy()
        error = g.second_ms.to_numpy() / 1000 - baseline
        p = g.quarter.to_numpy() / 4
        out.append(
            dict(
                baseline=key,
                predicted_gap=baseline[z].mean() - baseline[~z].mean(),
                residual_gap=error[z].mean() - error[~z].mean(),
                weighted_residual_gap=np.mean((z / p - (~z) / (1 - p)) * error),
            )
        )
    # Compare cost metrics separately for both arms; assignment is already known before second display.
    arm = []
    for ui in ("repeat", "reuse"):
        chosen = d.loc[d.second.eq(1) & d.assigned.eq(int(ui == "reuse"))]
        for key in MODELS:
            se = chosen[key] - chosen.seconds
            arm.append(
                dict(
                    ui=ui,
                    model=key,
                    n=len(chosen),
                    observed_s=chosen.seconds.sum(),
                    forecast_s=chosen[key].sum(),
                    mae=se.abs().mean(),
                    bias=se.mean(),
                )
            )
    return dict(
        robustness=diagnostics(d, "held_out"),
        sensitivity=bookends(v, g),
        adjustment=pd.DataFrame(out),
        by_arm=pd.DataFrame(arm),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    p.add_argument("--answers", type=Path)
    a = p.parse_args()
    if a.answers is None:
        result = retrospective(a.base)
    else:
        result = summarize(a.base, a.base / "node21-review.html", a.answers)
    write(result, a.out)
