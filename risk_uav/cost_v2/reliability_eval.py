"""Evaluate frozen probabilities, original risk and evidence coverage separately."""

from argparse import ArgumentParser
from pathlib import Path
from reliability_freeze import MODES, frozen, require, np, pd, PAIR, EVENT
from reliability_tasks import read_trial
from reliability_source import Checked
from reliability_reference import supplemental, coverage
from reliability_box import boxes
from unify_eval import (
    assess,
    reference,
    check_automatic,
    priorities,
    EXTRA,
    write,
    rankings,
    summarize_overlap,
    supported,
    skipped,
)
from unify_overlap import tracks, overlap


def metrics(task, seq, method, y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    require(len(y) == len(p) and np.all((p >= 0) & (p <= 1)), "Bad probabilities")
    r = p.clip(1e-8, 1 - 1e-8)
    bins = np.minimum(np.floor(p * 10).astype(int), 9)
    return dict(
        task=task,
        seq=seq,
        method=method,
        n=len(y),
        positive=int(y.sum()),
        mean=p.mean(),
        brier=np.mean((y - p) ** 2),
        logloss=-np.mean(y * np.log(r) + (1 - y) * np.log(1 - r)),
        ece=sum(abs((p[bins == i] - y[bins == i]).sum()) for i in range(10)) / len(y),
    )


def calibration(t, ref):
    d = (
        t["attributes"]
        .merge(ref, on=PAIR, validate="one_to_one")
        .merge(
            t["graph"][PAIR + ["known_p", "same_cond", "live"]],
            on=PAIR,
            validate="one_to_one",
        )
    )
    rows = []
    for s, g in [("total", d), *d.groupby("seq")]:
        known = g.audit.isin(["correct", "wrong"])
        same = g.audit.eq("correct")
        for m in ("unify", *MODES):
            rows.append(metrics("strict", s, m, same, g[m + "_p"]))
        for m in ("path", "separate", "calibrated"):
            q = g.known_p.where(g.live, 0) if m == "path" else g[m + "_known"]
            p = g.same_cond if m == "path" else g[m + "_identity"]
            rows.append(metrics("known", s, m, known, q))
            if known.any():
                rows.append(metrics("identity", s, m, same[known], p[known]))
    idx = d.calibrated_p.round(12)
    bins = np.minimum((idx * 10).astype(int), 9)
    tab = (
        d.assign(bin=bins, hit=d.audit.eq("correct"))
        .groupby("bin")
        .agg(
            count=("audit", "size"),
            probability=("calibrated_p", "mean"),
            confirmed=("hit", "mean"),
        )
        .reset_index()
    )
    return pd.DataFrame(rows), tab


def localization(base, t, *, open_checked=Checked):
    out = []
    with open_checked(base) as z:
        for r in t["roster"].itertuples():
            gt = reference(z, r)
            by, _ = tracks(base / "front" / r.seq)
            d = t["boxes"][t["boxes"].seq.eq(r.seq)].copy()
            lookup = {f: boxes(gt, f) for f in gt}
            d["iou"] = [
                overlap(by[a.track][a.t], lookup.get(a.t, np.empty((0, 4)))).max(
                    initial=0
                )
                for a in d.itertuples()
            ]
            require(len(d) == sum(map(len, by.values())), "Box coverage")
            out.append(d)
    d = pd.concat(out, ignore_index=True)
    rows = []
    for s, g in [("total", d), *d.groupby("seq")]:
        for a in ["det", "reliable"]:
            rows.append(
                dict(
                    **metrics("box", s, a, g.iou.ge(0.50), g[a].clip(0, 1)),
                    iou_mae=(g.iou - g["det" if a == "det" else "estimate"])
                    .abs()
                    .mean()
                )
            )
    return pd.DataFrame(rows)


def policy(trial, ref, dup):
    truth = {("link", r.seq, r.new, r.old): r.audit for r in ref.itertuples()}
    truth.update({("overlap", r.seq, r.a, r.b): r.audit for r in dup.itertuples()})
    d = trial["allocation"].copy()
    d["label"] = [truth[r.role, r.seq, r.i, r.j] for r in d.itertuples()]
    totals = []
    for (pct, m), g in d.groupby(["pct", "method"]):
        for s, v in g.groupby("seq"):
            require(
                v.price.sum() * 1000 <= v.cap_ms.iloc[0] + 1e-6
                and len(set(v.i) | set(v.j)) == 2 * len(v),
                "Invalid allocation",
            )
        totals.append(
            dict(
                pct=pct,
                method=m,
                pool=len(trial["pool"]),
                checks=len(g),
                deferred=len(trial["pool"]) - len(g),
                overlaps=g.role.eq("overlap").sum(),
                estimated_s=g.price.sum(),
                value=g.value.sum(),
                known=g.label.isin(["correct", "wrong"]).sum(),
                same=g.label.eq("correct").sum(),
                different=g.label.eq("wrong").sum(),
                unknown=g.label.eq("unknown").sum(),
                returns=g.label.eq("returns").sum(),
            )
        )
    return pd.DataFrame(totals)


def evaluate(base, *, snapshots=frozen, queues=read_trial, open_checked=Checked):
    t = snapshots(base)
    ref, ends, sources, duplicates, frames = assess(base, t, base, open_checked=open_checked)
    custom = ("no_road", "unify", *MODES)
    a, b, prev = check_automatic(t, ref, ends, extra=(*EXTRA, *custom), custom=custom)
    p, _ = priorities(t, ref, ends)
    attr = t["attributes"].merge(ref, on=PAIR, validate="one_to_one")
    index = supported(ends)
    lead = []
    x = attr.merge(t["scores"], on=PAIR, validate="one_to_one")
    for col in ["score", "fusion_p", "unify_p", *[m + "_p" for m in MODES]]:
        v = x.sort_values(
            [*EVENT, col, "old"], ascending=[True, True, True, False, True]
        ).drop_duplicates(EVENT)
        lead.append(
            dict(
                method=col,
                events=t["roster"].events.sum(),
                proposed=len(v),
                available=x[x.audit.eq("correct")].groupby(EVENT).ngroups,
                same=v.audit.eq("correct").sum(),
                wrong=v.audit.eq("wrong").sum(),
                returns=v.audit.eq("returns").sum(),
                unknown=v.audit.eq("unknown").sum(),
                skipped=sum(
                    skipped(r.seq, r.old, r.new, ends, index)
                    for r in v[v.audit.eq("correct")].itertuples()
                ),
            )
        )
    pairs, geometry = summarize_overlap(t, duplicates, frames)
    scores, bins = calibration(t, ref)
    trial = queues(base)
    extra = supplemental(base, t, ref, duplicates, open_checked=open_checked)
    return dict(
        automatic=a,
        by_video=b,
        sources=sources,
        overlap=pairs,
        geometry=geometry,
        priority14=prev,
        priority15=p,
        attributes=rankings(t, attr),
        ranking=pd.DataFrame(lead),
        coverage=coverage(extra),
        calibration=scores,
        bins=bins,
        allocation=policy(trial, ref, duplicates),
        workload=trial["counts"],
        localization=localization(base, t, open_checked=open_checked),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(evaluate(a.base), a.out)
