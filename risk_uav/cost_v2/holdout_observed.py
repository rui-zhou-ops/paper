"""Validate a real local four-arm export. No generated responses or imputed times."""

from argparse import ArgumentParser
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from holdout_eval import scored
from holdout_trial import (
    trial,
    decision,
    disagree,
    outstanding,
    effects,
    ARMS,
    require,
    pd,
    np,
)
from holdout_review import build, tag
from proximal_history import write
from netcost_audit import identity

STAGES = ("initial", "qa", "redo", "pending")


def validate(base, page, answers):
    v = trial(base)
    with TemporaryDirectory() as folder:
        copy = Path(folder) / "review.html"
        build(base, copy)
        require(copy.read_bytes() == page.read_bytes(), "Changed trial page")
    groups = [d.sort_values("position") for _, d in v.groupby("group")]
    n = len(groups)
    require(n and n % 4 == 0, "Incomplete block")
    raw = json.loads(answers.read_text(encoding="utf-8-sig"))
    rows = raw["rows"]
    require(
        raw["tag"] == tag() and 2 * n <= len(rows) <= 4 * n, "Wrong or incomplete trial"
    )
    qa = np.argsort([g.qa.iloc[0] for g in groups]).tolist()
    plan = [(0, k) for k in range(n)] + [(1, k) for k in qa]
    visits = [{} for g in groups]
    for j, r in enumerate(rows):
        require(
            j < len(plan)
            and j == r["j"]
            and (r["stage"], r["k"]) == plan[j]
            and r["done"] is True,
            "Visit order",
        )
        stage, k = plan[j]
        t = groups[k]
        for key in ["active", "detail", "views", "edits", "pauses"]:
            require(type(r[key]) is int and r[key] >= 0, "Invalid clock or counter")
        require(
            0 < r["active"]
            and r["detail"] <= r["active"]
            and (r["views"] or r["detail"] == 0),
            "Invalid timing",
        )
        require(
            type(r["all"]) is bool
            and (not r["all"] or (stage == 0 and t.arm.iloc[0].endswith("_stop"))),
            "Invalid expansion",
        )
        decision(t, r, stage == 0)
        seen = set(r["seen"])
        require(
            len(seen) == len(r["seen"]) and seen <= set(range(len(t))),
            "Invalid display coverage",
        )
        if r["target"] in ("vehicle", "shift"):
            require(
                seen == {k for k, v in enumerate(r["labels"]) if v is not None},
                "Incomplete labeling",
            )
        visits[k][stage] = r
        if stage == 1 and disagree(visits[k][0], r):
            plan.append((2, k))
        if j == len(plan) - 1 and stage != 3:
            for i in qa:
                if outstanding(groups[i], visits[i].get(2, visits[i][1])):
                    plan.append((3, i))
    require(len(plan) == len(rows), "Unfinished rework or unresolved handling")
    return groups, visits


def outcomes(t, r, ref, initial):
    k, blocked = decision(t, r, initial)
    accepted = k is not None
    direct = accepted and bool(ref.direct.iloc[k])
    chosen = ref.audit.iloc[k] if accepted else None
    same = bad = known = correct = unknown = 0
    for y, a in zip(r["labels"], ref.audit, strict=True):
        if y is None:
            continue
        h = identity(y)
        same += h == "same"
        if a == "unknown":
            unknown += 1
        elif h in ("same", "different"):
            known += 1
            correct += (a == "correct") == (h == "same")
            bad += (a == "correct") != (h == "same")
    return dict(
        events=1,
        candidates=len(t),
        labels=sum(y is not None for y in r["labels"]),
        strict_reference=ref.audit.ne("unknown").sum(),
        identity_known=known,
        identity_agree=correct,
        identity_disagree=bad,
        answered_unknown=unknown,
        multiple=int(same > 1),
        accepted=int(accepted),
        direct=int(direct),
        unknown=int(chosen == "unknown"),
        wrong=int(chosen in ("wrong", "returns")),
        skip=int(accepted and ref.skipped.iloc[k]),
        available=int(ref.direct.any()),
        missed=int(ref.direct.any() and not direct),
        nonvehicle=int(r["target"] == "other"),
        blocked=int(blocked),
        offset=int(
            r["target"] == "shift"
            or any((y or "").endswith("_shift") for y in r["labels"])
        ),
        uncertain=int(r["target"] == "uncertain" or "uncertain" in r["labels"]),
        still_open=int(outstanding(t, r)) if not initial else np.nan,
    )


def details(base, page, answers):
    groups, visits = validate(base, page, answers)
    _, _, x = scored(base)
    costs = []
    quality = []
    stage_data = []
    for t, m in zip(groups, visits, strict=True):
        z = t.iloc[0]
        ref = x[(x.seq == z.seq) & (x.new == z.target)].set_index("old").loc[t.other]
        a = m[0]
        end = m[max(m)]
        prefix = dict(block=z.block, arm=z.arm, changed=z.changed)
        for stage, r in [("initial", a), ("qa", m[1]), ("final", end)]:
            quality.append(
                dict(**prefix, stage=stage, **outcomes(t, r, ref, stage == "initial"))
            )
        missed = [
            i
            for i, y in enumerate(a["labels"])
            if y is None and a["target"] in ("vehicle", "shift")
        ]
        cost = dict(
            **prefix,
            events=1,
            early=int(bool(missed)),
            deferred=len(missed),
            later_same=sum(identity(end["labels"][i]) == "same" for i in missed),
            revised=int(decision(t, a, True)[0] != decision(t, end, False)[0]),
            override=int(a["all"]),
            ms=sum(r["active"] for r in m.values())
        )
        for j, name in enumerate(STAGES):
            r = m.get(j)
            stats = {
                key: r[key] if r else 0
                for key in ["active", "detail", "views", "edits", "pauses"]
            }
            stage_data.append(
                dict(
                    **prefix,
                    stage=name,
                    handled=int(r is not None),
                    labels=sum(y is not None for y in r["labels"]) if r else 0,
                    **stats
                )
            )
            cost[name] = stats["active"]
        costs.append(cost)
    return pd.DataFrame(costs), pd.DataFrame(quality), pd.DataFrame(stage_data)


def summarize(base, page, answers):
    c, q, t = details(base, page, answers)
    require((c.ms == c[list(STAGES)].sum(axis=1)).all(), "Time imbalance")
    sums = (
        t.drop(columns=["block", "changed"])
        .groupby(["arm", "stage"])
        .sum()
        .reset_index()
    )
    sums["active_s"] = sums.pop("active") / 1000
    sums["detail_s"] = sums.pop("detail") / 1000
    sums["other_s"] = sums.active_s - sums.detail_s
    total = c.drop(columns=["block", "changed", *STAGES]).groupby("arm").sum()
    total["total_s"] = total.pop("ms") / 1000
    total["per_event_s"] = total.total_s / total.events
    total["median_s"] = c.groupby("arm").ms.median() / 1000
    total["delta_vs_full_s"] = total.per_event_s - total.at["score_full", "per_event_s"]
    qual = (
        q.drop(columns=["block", "changed"])
        .groupby(["arm", "stage"])
        .sum(min_count=1)
        .reset_index()
    )
    stages = []
    for name in ["ms", *STAGES]:
        v = (
            c.pivot(index="block", columns="arm", values=name)[list(ARMS)].to_numpy()
            / 1000
        )
        a, b, d, e = v.T
        stages.append(
            dict(
                stage="total" if name == "ms" else name,
                ranking=((b - a + e - d) / 2).mean(),
                stopping=((d - a + e - b) / 2).mean(),
                interaction=(e - d - b + a).mean(),
                combined=(e - a).mean(),
            )
        )
    return dict(
        timing=sums,
        totals=total.reset_index(),
        quality=qual,
        effects=effects(c),
        components=pd.DataFrame(stages),
    )


if __name__ == "__main__":
    p = ArgumentParser()
    for k in ["base", "page", "answers", "out"]:
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers), a.out)
