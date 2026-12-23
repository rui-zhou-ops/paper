"""Post-score diagnostics only. No change to locked assignments or the reference."""

from pathlib import Path
from argparse import ArgumentParser
from itertools import product
from proximal_eval import joined, metrics, best, keys
from proximal_history import (
    KEY,
    EVENT,
    PAIR,
    reference,
    load_tracks,
    match_frame,
    tracks,
    require,
    pd,
    np,
    write,
)
from proximal_freeze import Checked
from proximal_observed import verify
from separation_eval import stable_id, group_tracks, rows


def matched_rank(x):
    result = []
    for seq, d in [("total", x), *x.groupby("seq")]:
        for layer, v in [("all", d), ("multi", d[d.multi])]:
            baseline = best(v, "score")
            common = v[v.eligible]
            filtered = best(common, "score")
            for name, f in [
                ("original", baseline),
                ("eligible_score", filtered),
                *[(k, best(common, k)) for k in ("static", "local", "points", "joint")],
            ]:
                j = f[EVENT + ["old", "direct"]].merge(
                    filtered[EVENT + ["old", "direct"]],
                    on=EVENT,
                    suffixes=("", "_base"),
                )
                result.append(
                    dict(
                        seq=seq,
                        layer=layer,
                        model=name,
                        events=v.groupby(EVENT).ngroups,
                        leads=len(f),
                        changed_on_common=j.old.ne(j.old_base).sum(),
                        same=f.audit.eq("correct").sum(),
                        direct=f.direct.sum(),
                        wrong=f.audit.eq("wrong").sum(),
                        gained=(j.direct & ~j.direct_base).sum(),
                        lost=(~j.direct & j.direct_base).sum(),
                        held=v.groupby(EVENT).ngroups - len(f),
                    )
                )
    return pd.DataFrame(result)


def single(base, t, x, a):
    # Single-observation center matches are NEVER promoted to strict endpoint identities.
    one = x[x.new_count.eq(1)].copy()
    require(one.audit.eq("unknown").all(), "Unexpected strict support")
    matched = []
    with Checked(base) as z:
        for r in t["roster"].itertuples():
            v = one[one.seq == r.seq]
            gt = reference(z, r)
            path = base / "front" / r.seq / "sort.txt"
            seq = load_tracks(path)
            fragments = group_tracks(rows(path))
            own = {
                (f, k): g
                for f in seq.keys() & gt.keys()
                for g, k in match_frame(gt[f], seq[f], iou_threshold=0.5).items()
            }
            for edge in v.itertuples():
                center = own.get((edge.start, edge.new))
                past = stable_id(own, fragments[edge.old][-5:], edge.old)
                matched.append(
                    dict(
                        seq=edge.seq,
                        start=edge.start,
                        new=edge.new,
                        old=edge.old,
                        proxy=(
                            "none"
                            if center is None or past is None
                            else "aligned" if center == past else "different"
                        ),
                    )
                )
    d = one.merge(pd.DataFrame(matched), on=PAIR, validate="one_to_one").merge(
        a.query("side=='head'").rename(columns={"track": "new"})[
            ["seq", "new", "nearby_ref", "matched", "nearby_conflict"]
        ],
        on=["seq", "new"],
        validate="many_to_one",
    )
    require(len(d) == len(one), "Single box coverage")
    results = []
    for layer, v in [
        ("any", d),
        ("adjacent", d[d.nearby_ref]),
        ("missing", d[~d.nearby_ref]),
    ]:
        for name in ("score", "margin", "hit"):
            f = v.sort_values(
                (
                    [*EVENT, name, "score", "old"]
                    if name != "score"
                    else [*EVENT, name, "old"]
                ),
                ascending=[True, True, True]
                + ([False, False, True] if name != "score" else [False, True]),
            ).drop_duplicates(EVENT)
            results.append(
                dict(
                    layer=layer,
                    rank=name,
                    edges=len(v),
                    events=len(f),
                    matched=f.matched.sum(),
                    nearby_conflict=f.nearby_conflict.sum(),
                    any_aligned=v[v.proxy == "aligned"].groupby(EVENT).ngroups,
                    aligned=f.proxy.eq("aligned").sum(),
                    different=f.proxy.eq("different").sum(),
                    missing=f.proxy.eq("none").sum(),
                    supported=f.margin.ge(0.2).sum(),
                )
            )
    return pd.DataFrame(results)


def trigger(d):
    out = []
    for arm, x in d.groupby("arm"):
        for pos, z in [
            ("all", x),
            ("first", x[x.position == 1]),
            ("later", x[x.position > 1]),
        ]:
            out.append(
                dict(
                    arm=arm,
                    scope=pos,
                    assigned=len(z),
                    seen=(~z.covered).sum(),
                    revisit_s=(z.active.sum() - z.commit.sum()) / 1000,
                    all_s=z.active.sum() / 1000,
                    with_context_s=z.detail.sum() / 1000,
                    without_context_s=(z.active.sum() - z.detail.sum()) / 1000,
                    auto=z.auto.sum(),
                    full=z.full.sum(),
                    initial_noncar=z.initial.eq("other").sum(),
                    final_noncar=z.yellow.eq("other").sum(),
                    revised=(~z.covered & z.initial.ne(z.yellow)).sum(),
                )
            )
    return pd.DataFrame(out)


def robust(d):
    groups = d.groupby(["pair", "group", "arm"], as_index=False)[
        ["active", "detail", "commit"]
    ].sum()
    order = groups.sort_values(["pair", "group"])
    first = order.arm.eq("adaptive").to_numpy()[::2]
    require(first.sum() == 4, "Bad arm balance")
    out = []
    for name, y in [
        ("primary", order.active),
        ("initial_only", order.commit),
        ("not_expanded", order.active - order.detail),
    ]:
        a = y.to_numpy().reshape(-1, 2)
        signs = np.array([z for z in product((-1, 1), repeat=len(a)) if sum(z) == 0])
        dif = a[:, 0] - a[:, 1]
        obs = dif * np.where(first, 1, -1)
        remaining = (obs.sum() - obs) / (len(obs) - 1) / 1000
        out.append(
            dict(
                scope=name,
                delta=obs.mean() / 1000,
                earlier=obs[first].mean() / 1000,
                later=obs[~first].mean() / 1000,
                omit_min=remaining.min(),
                omit_max=remaining.max(),
                extreme=(abs(signs @ dif) >= abs(obs.sum())).sum(),
                paths=len(signs),
            )
        )
    return pd.DataFrame(out)


def human_target(d):
    # One unit per yellow track. Repeated answers to the same target are correlated.
    g = d.sort_values("position").groupby("group")
    v = g.first()
    v["mixed"] = g.yellow.nunique() > 1
    v["all_vehicle"] = g.yellow.apply(lambda x: x.isin(["vehicle", "shift"]).all())
    v["all_other"] = g.yellow.apply(lambda x: x.eq("other").all())
    v["all_unknown"] = g.yellow.apply(lambda x: x.eq("uncertain").all())
    output = []
    for key, sub in [
        ("all", v),
        ("no_box", v[~v.matched]),
        ("matched", v[v.matched]),
        ("single", v[v.kind.isin(["isolated", "single"])]),
        ("thin", v[v.kind.isin(["isolated", "weak"])]),
    ]:
        output.append(
            dict(
                layer=key,
                n=len(sub),
                matched=sub.matched.sum(),
                first_vehicle=sub.initial.isin(["vehicle", "shift"]).sum(),
                first_other=sub.initial.eq("other").sum(),
                first_unknown=sub.initial.eq("uncertain").sum(),
                all_vehicle=sub.all_vehicle.sum(),
                all_other=sub.all_other.sum(),
                all_unknown=sub.all_unknown.sum(),
                mixed=sub.mixed.sum(),
            )
        )
    return pd.DataFrame(output)


def summarize(base, answers):
    from effort_feasibility import summarize as bound

    t, x, a, _ = joined(base, 22)
    d = verify(base, base / "node22-review.html", answers)
    return dict(
        feasibility=pd.DataFrame([bound(22, "proximal/legacy")]),
        human_target=human_target(d),
        matched_rank=matched_rank(x),
        single=single(base, t, x, a),
        trigger=trigger(d),
        robust=robust(d),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for f in ("base", "answers", "out"):
        p.add_argument("--" + f, type=Path, required=True)
    args = p.parse_args()
    write(summarize(args.base, args.answers), args.out)
