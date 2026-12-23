"""Post hoc treatment checks, human support and price sensitivity at fixed clock budgets."""

from argparse import ArgumentParser
from pathlib import Path
from multiframe_observed import responses, write, require, pd, np
from multiframe_freeze import read_queue, frozen, balanced, rates
from multiframe_source import Checked
from reliability_tasks import budget
from reliability_eval import policy
from unify_eval import assess


def reprice(base, v):
    # The human trial has no overlap tasks. Retain the historical overlap price.
    t = frozen(base)
    q = read_queue(base)
    control = v[v.ui.eq("repeat")]
    unit = len(control)
    link = control.active.sum() / unit / 1000
    old, dup, obs = rates()
    caps = {
        (s, k): int(d.price.sum() * 1000 * k / 100)
        for s, d in q["pool"].groupby("seq")
        for k in (10, 20, 30)
    }
    require(
        all(caps[r.seq, r.pct] == r.cap_ms for r in q["allocation"].itertuples()),
        "Budget changed",
    )
    p, standard = budget(t, (link, dup, obs), ticks_per_ms=unit, caps=caps)
    d = p.merge(
        q["pool"][["role", "seq", "i", "j", "layer"]],
        on=["role", "seq", "i", "j"],
        validate="one_to_one",
    )
    require(len(d) == len(q["pool"]), "Changed pool")
    rows = [standard]
    for (s, pct), cap in caps.items():
        g = d[d.seq == s]
        ids, _, _ = balanced(g, cap, ticks_per_ms=unit)
        rows.append(g.iloc[ids].assign(pct=pct, method="stratified", cap_ms=cap))
    ref, _, _, pairs, _ = assess(base, t, base, open_checked=Checked)
    result = policy(
        dict(pool=p, allocation=pd.concat(rows, ignore_index=True)), ref, pairs
    )
    result["link_s"] = link
    result["overlap_s"] = dup
    return result


def support(v):
    out = []
    for name, g in [("all", v), *v.groupby("kind")]:
        yes = g.human.isin(["same", "same_shift"])
        no = g.human.isin(["different", "different_shift"])
        stages = {
            "strict": g.original.ne("unknown"),
            "window": g.original.eq("unknown") & g.window.ne("unknown"),
            "multi": g.window.eq("unknown") & g.enhanced.ne("unknown"),
            "pending": g.enhanced.eq("unknown"),
        }
        require(
            np.stack(list(stages.values())).sum(0).min() == 1
            and np.stack(list(stages.values())).sum(0).max() == 1,
            "Evidence overlap",
        )
        for stage, mask in stages.items():
            same = g.enhanced.eq("correct")
            other = g.enhanced.eq("wrong")
            out.append(
                dict(
                    cohort=name,
                    stage=stage,
                    n=mask.sum(),
                    same=(mask & same).sum(),
                    different=(mask & other).sum(),
                    accept=(mask & yes).sum(),
                    reject=(mask & no).sum(),
                    skip=(mask & g.human.eq("na")).sum(),
                    agree=(mask & ((same & yes) | (other & no))).sum(),
                    yellow_other=(mask & g.valid.eq("other")).sum(),
                    flagged_shift=(
                        mask & (g.valid.eq("shift") | g.human.str.endswith("_shift"))
                    ).sum(),
                )
            )
    return pd.DataFrame(out)


def stress(v):
    # Descriptive only. Outcome-based exclusions and first-page baselines are not randomized.
    groups = v.groupby("pair")
    active = groups.valid.agg(lambda x: x.isin(["vehicle", "shift"]).all())
    shown = groups.reused.any()
    summary = []
    for name, cond in [
        ("all", active | ~active),
        ("vehicle_both", active),
        ("triggered", shown),
        ("not_triggered", ~shown),
    ]:
        g = v[v.pair.isin(cond[cond].index)]
        if g.empty:
            continue
        z = g.pivot(index="pair", columns=["ui", "position"], values="active")
        diff = z["reuse", 2] - z["repeat", 2]
        first = z["reuse", 1] - z["repeat", 1]
        summary.append(
            dict(
                cohort=name,
                pairs=len(z),
                first_s=first.sum() / 1000,
                second_s=diff.sum() / 1000,
                both_s=(first + diff).sum() / 1000,
                interaction_s=(diff - first).sum() / 1000,
                second_faster=(diff < 0).sum(),
                interaction_faster=(diff < first).sum(),
            )
        )
    return pd.DataFrame(summary)


def summarize(base, page, answers):
    v = responses(base, page, answers)
    return dict(repriced=reprice(base, v), evidence=support(v), trigger=stress(v))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "page", "answers", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers), a.out)
