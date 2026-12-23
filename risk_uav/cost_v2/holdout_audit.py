"""Secondary analysis of the verified four-arm export. No per-break output."""

from argparse import ArgumentParser
from fractions import Fraction
from pathlib import Path

from holdout_diagnose import more_evidence
from holdout_eval import scored, write
from holdout_observed import validate, identity
from holdout_trial import ARMS, decision, effects, pd, require


def compatible(d):
    """Invert the two-sided test under an additional constant additive effect in ms."""
    values = [int(x) for x in d]
    n, total = len(values), sum(values)
    require(n == 16, "Expected both comparisons in each of eight complete blocks")
    # For a subset of swapped pairs with sum u and size k, the two-sided
    # tail at tau is (u - k*tau) * (total - u - (n-k)*tau) <= 0.
    subsets = [(0, 0)]
    for value in values:
        subsets += [(u + value, k + 1) for u, k in subsets]
    paths = len(subsets)

    def tail(tau):
        p, q = tau.numerator, tau.denominator
        return sum(
            (q * u - k * p) * (q * (total - u) - (n - k) * p) <= 0 for u, k in subsets
        )

    lower, upper = [], []
    for u, k in subsets:
        if 0 < k < n:
            a, b = Fraction(u, k), Fraction(total - u, n - k)
            lower.append(min(a, b))
            upper.append(max(a, b))
    # Empty and full subsets always count. Accept p > .05 per comparison.
    ix = paths // 20 - 2
    lo = sorted(lower)[ix]
    hi = sorted(upper, reverse=True)[ix]
    step = Fraction(1, 10**6)
    for edge, away in [(lo, -step), (hi, step)]:
        require(tail(edge) * 20 > paths >= tail(edge + away) * 20, "Loose bounds")
    return dict(
        paths=paths,
        tail=tail(0),
        lower95_s=float(lo / 1000),
        upper95_s=float(hi / 1000),
    )


def contrast(c):
    estimates = effects(c).set_index("factor")
    a = c.pivot(index="block", columns="arm", values="ms")[list(ARMS)]
    rows = []
    for factor, order in [
        ("ranking", [0, 2, 1, 3]),
        ("stopping", [0, 1, 2, 3]),
    ]:
        m = a.iloc[:, order].to_numpy()
        d = m[:, 2:] - m[:, :2]
        bounds = compatible(d.ravel())
        require(
            bounds["tail"] == estimates.at[factor, "tail"]
            and bounds["paths"] == estimates.at[factor, "paths"]
            and abs(d.mean() / 1000 - estimates.at[factor, "delta_s"]) < 1e-10,
            "Independent swap check failed",
        )
        base = m[:, :2].sum()
        active = m[:, 2:].sum()
        dropped = (d.sum() - d.sum(axis=1)) / (d.size - 2) / 1000
        u = c[c.arm.isin([ARMS[i] for i in order[:2]])]
        v = c[c.arm.isin([ARMS[i] for i in order[2:]])]
        rows.append(
            dict(
                factor=factor,
                pairs=d.size,
                base_s=base / 1000,
                active_s=active / 1000,
                delta_s=d.mean() / 1000,
                relative=active / base - 1,
                detail_delta_s=(v.detail.sum() - u.detail.sum()) / 1000,
                remainder_delta_s=(active - base - v.detail.sum() + u.detail.sum())
                / 1000,
                base_views=u.views.sum(),
                active_views=v.views.sum(),
                leave_block_min_s=dropped.min(),
                leave_block_max_s=dropped.max(),
                **bounds
            )
        )
    return pd.DataFrame(rows)


def evidence(relations):
    """Check the same frozen final decisions under pre-existing evidence extensions."""
    rows = []
    for name, g in [
        ("all", relations),
        ("accepted", relations[relations.selected]),
        ("deferred", relations[relations.deferred]),
    ]:
        for rule in ["original", "window", "enhanced"]:
            known = g[rule].isin(["correct", "wrong"])
            labelled = g.judgement.isin(["same", "different"])
            same = g.judgement.eq("same")
            supported = g[rule].eq("correct")
            rows.append(
                dict(
                    subset=name,
                    rule=rule,
                    candidates=len(g),
                    binary=labelled.sum(),
                    same=same.sum(),
                    known=known.sum(),
                    compared=(known & labelled).sum(),
                    same_agree=(same & supported).sum(),
                    different_agree=(known & ~supported & labelled & ~same).sum(),
                    false_same=(known & ~supported & same).sum(),
                    false_different=(supported & labelled & ~same).sum(),
                    same_unknown=(~known & same).sum(),
                    different_unknown=(~known & labelled & ~same).sum(),
                    no_label=(~labelled).sum(),
                )
            )
    return pd.DataFrame(rows)


def answer_state(row):
    return (row["target"], *row["labels"])


def audit(base, page, answers):
    groups, visits = validate(base, page, answers)
    t, _, x = scored(base)
    links = more_evidence(base, t)
    ref = x[["seq", "new", "old", "audit", "direct"]].merge(
        links, on=["seq", "new", "old"], validate="one_to_one"
    )
    require(len(ref) == len(x) and ref.audit.equals(ref.original), "Reference drift")
    ref = ref.set_index(["seq", "new", "old"])
    counts, relations = [], []
    for tasks, visits_here in zip(groups, visits, strict=True):
        v = tasks.iloc[0]
        first, qa, last = [visits_here[j] for j in [0, 1, max(visits_here)]]
        redo = visits_here.get(2)
        choices = [
            decision(tasks, r, i == 0)[0] for i, r in enumerate([first, qa, last])
        ]
        label, check, final = [r["labels"] for r in [first, qa, last]]
        omitted = [
            i
            for i, y in enumerate(label)
            if y is None and first["target"] in ("vehicle", "shift")
        ]
        differ = [
            i
            for i, (a, b) in enumerate(zip(label, check, strict=True))
            if a is not None and b is not None and a != b
        ]
        target = first["target"] != qa["target"]
        require(bool(target or differ) == bool(redo), "Rework mismatch")
        confirmed = []
        for i, old in enumerate(tasks.other):
            r = ref.loc[v.seq, v.target, old]
            confirmed.append(r.original in ("correct", "wrong"))
            deferred = i in omitted
            if deferred:
                require(
                    i not in first["seen"]
                    and choices[0] is not None
                    and tasks["last"].iloc[i] < tasks["last"].iloc[choices[0]],
                    "Unexpected deferral",
                )
            relations.append(
                dict(
                    original=r.original,
                    window=r.window,
                    enhanced=r.enhanced,
                    judgement=identity(final[i]),
                    selected=i == choices[2],
                    deferred=deferred,
                )
            )
        counts.append(
            dict(
                arm=v.arm,
                block=v.block,
                events=1,
                initial_order=v.group,
                qa_order=v.qa,
                changed=int(v.changed),
                ms=sum(r["active"] for r in visits_here.values()),
                detail=sum(r["detail"] for r in visits_here.values()),
                views=sum(r["views"] for r in visits_here.values()),
                early=int(bool(omitted)),
                deferred=len(omitted),
                qa_filled=sum(check[i] is not None for i in omitted),
                final_filled=sum(final[i] is not None for i in omitted),
                older_same=sum(identity(final[i]) == "same" for i in omitted),
                early_redo=int(bool(omitted and redo)),
                redo=int(bool(redo)),
                target_disagreement=int(target),
                label_disagreement=int(bool(differ)),
                initial_uncertain=sum(label[i] == "uncertain" for i in differ),
                initial_offset=sum(label[i].endswith("_shift") for i in differ),
                redo_agree_initial=int(
                    bool(redo) and answer_state(redo) == answer_state(first)
                ),
                redo_agree_qa=int(
                    bool(redo) and answer_state(redo) == answer_state(qa)
                ),
                qa_choice_change=int(choices[0] != choices[1]),
                final_choice_change=int(choices[0] != choices[2]),
                target_excluded=sum(
                    y is None and last["target"] == "other" for y in final
                ),
                complete_reference=int(all(confirmed)),
                incomplete_no_link=int(not all(confirmed) and choices[2] is None),
            )
        )
    c = pd.DataFrame(counts)
    checks = c.drop(columns=["block", "ms", "detail", "views"]).groupby("arm").sum()
    for key in ("initial_order", "qa_order"):
        checks[key] /= checks.events
    require(
        c.groupby("block").changed.nunique().eq(1).all(), "Mixed first-choice strata"
    )
    z = c.groupby(["changed", "arm"], as_index=False).agg(
        events=("events", "sum"),
        active_s=("ms", "sum"),
        detail_s=("detail", "sum"),
        views=("views", "sum"),
        early=("early", "sum"),
        redo=("redo", "sum"),
    )
    z[["active_s", "detail_s"]] /= 1000
    return dict(
        contrasts=contrast(c),
        verification=checks.reset_index(),
        support=evidence(pd.DataFrame(relations)),
        strata=z,
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for k in ["base", "page", "answers", "out"]:
        parser.add_argument("--" + k, type=Path, required=True)
    args = parser.parse_args()
    write(audit(args.base, args.page, args.answers), args.out)
