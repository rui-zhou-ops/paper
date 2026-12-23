"""Supplementary audits on the verified node 23 export. Only return cohort summaries."""

from argparse import ArgumentParser
from fractions import Fraction
from itertools import product
from pathlib import Path
from netcost_observed import verify
from netcost_trial import pd, np, require
from netcost_data import cohorts
from proximal_history import write


def paired(events):
    a = events.query("arm=='joint'").sort_values("pair").set_index("pair")
    b = events.query("arm=='score'").sort_values("pair").set_index("pair")
    require(
        len(a) == len(b) == 10
        and a.index.equals(b.index)
        and a.changed.equals(b.changed),
        "Incomplete pairs",
    )
    x, y = a.ms.to_numpy(), b.ms.to_numpy()
    d = x - y
    earlier = a.position.to_numpy() < b.position.to_numpy()
    layer = a.changed.to_numpy().astype(bool)
    # Independent enumeration via arm swaps, in integer ms. A sharp common
    # multiplier r maps both members' observed times to a control scale.
    bounds = []
    tail = paths = always = 0
    for pattern in product([False, True], repeat=len(d)):
        mask = np.array(pattern)
        first = earlier ^ mask
        if any(2 * first[h].sum() != h.sum() for h in (layer, ~layer)):
            continue
        paths += 1
        tail += int(abs(d[mask].sum() - d[~mask].sum()) >= abs(d.sum()))
        if mask.all() or not mask.any():
            always += 1
            continue

        # |u-v| >= |u+v| iff u*v<=0. Each sub-sum of (x - r*y)
        # crosses zero at that subset's ratio. Include equality in both tails.
        def ratio(m):
            return Fraction(int(x[m].sum()), int(y[m].sum()))

        bounds.append(sorted([ratio(mask), ratio(~mask)]))
    full = Fraction(int(x.sum()), int(y.sum()))
    require(
        paths == 120 and always == 2 and all(l <= full <= u for l, u in bounds),
        "Bad randomization support",
    )
    k = paths // 20 + 1 - always
    lo = sorted(l for l, _ in bounds)[k - 1]
    hi = sorted((u for _, u in bounds), reverse=True)[k - 1]

    def count(r):
        return always + sum(l <= r <= u for l, u in bounds)

    require(
        count(1) == tail and count(lo) > paths * 0.05 and count(hi) > paths * 0.05,
        "Inversion mismatch",
    )
    require(
        count(lo - Fraction(1, 10**8)) <= paths * 0.05
        and count(hi + Fraction(1, 10**8)) <= paths * 0.05,
        "Loose endpoints",
    )
    trimmed = np.sort(d)
    exact = pd.DataFrame(
        [
            dict(
                paths=paths,
                tail=tail,
                p=tail / paths,
                ratio=float(full),
                lower95=float(lo),
                upper95=float(hi),
                trim_one_s=trimmed[1:-1].mean() / 1000,
                trim_two_s=trimmed[2:-2].mean() / 1000,
                drop_two_largest_abs_s=d[np.argsort(np.abs(d))[:-2]].mean() / 1000,
            )
        ]
    )
    match = a.seq.to_numpy() == b.seq.to_numpy()
    early = a.omitted.to_numpy() > 0
    strata = []
    for name, m in [
        ("all", np.ones(len(x), bool)),
        ("joint_first", earlier),
        ("joint_last", ~earlier),
        ("same_video", match),
        ("across_video", ~match),
        ("stopped", early),
        ("no_stop", ~early),
        ("changed", layer),
        ("unchanged", ~layer),
    ]:
        if not m.any():
            continue
        strata.append(
            dict(
                subset=name,
                pairs=m.sum(),
                score_s=y[m].sum() / 1000,
                joint_s=x[m].sum() / 1000,
                delta_s=d[m].sum() / 1000,
                mean_s=d[m].mean() / 1000,
                median_s=np.median(d[m]) / 1000,
                faster=(d[m] < 0).sum(),
                equal=(d[m] == 0).sum(),
                slower=(d[m] > 0).sum(),
            )
        )
    return exact, pd.DataFrame(strata)


def identity(y):
    if y in ("same", "same_shift"):
        return "same"
    if y in ("different", "different_shift"):
        return "different"
    return y


def opportunity(ref, labels, target, col):
    # Final labels only. Sequence counts under a common rule, no fabricated
    # initial responses, trigger behavior, reading times or scoring labels.
    if target != "vehicle":
        return 0
    rows = (
        ref.assign(human=labels)
        .reset_index()
        .sort_values([col, "old"], ascending=[False, True])
    )
    latest = None
    skipped = 0
    for r in rows.itertuples():
        if latest is not None and r.gap > latest:
            skipped += 1
        elif r.human == "same_shift":
            break
        elif r.human == "same":
            latest = min(latest, r.gap) if latest is not None else r.gap
    return skipped


def followup(base, groups, rows, states, data):
    """Apply the prior two evidence rules only after final choices are fixed."""
    from proximal_history import READERS
    from proximal_freeze import Checked
    from multiframe_reference import enhance

    by_group = []
    for k, t in enumerate(groups):
        indices = [j for j, r in enumerate(rows) if r["k"] == k]
        init, final = rows[indices[0]], rows[indices[-1]]
        chosen = states[indices[-1]][1]
        by_group.append(
            t.assign(
                link=[j == chosen for j in range(len(t))],
                deferred=[label is None for label in init["labels"]],
                same=[identity(label) == "same" for label in final["labels"]],
            )
        )
    joined = []
    readers = {**READERS, 22: Checked}
    for i, g in pd.concat(by_group).groupby("node"):
        t, x = data[i]
        roster = t["roster"].query("seq in @g.seq")
        keys = g.rename(columns={"target": "new", "other": "old"})
        v = keys.merge(
            x[["seq", "new", "old", "audit"]],
            on=["seq", "new", "old"],
            validate="one_to_one",
        )
        extra, _ = enhance(
            base.parent / f"node{i}",
            {"roster": roster},
            v,
            pd.DataFrame(columns=["seq"]),
            open_checked=readers[i],
        )
        out = v.merge(
            extra.rename(columns={"i": "new", "j": "old"}),
            on=["seq", "new", "old"],
            validate="one_to_one",
        )
        require(
            len(out) == len(g) and (out.original == out.audit).all(),
            "Bad supplemental join",
        )
        joined.append(out)
    v = pd.concat(joined)
    summary = []
    for arm, d in v.groupby("arm"):
        for subset, z in [
            ("all", d),
            ("selected", d[d.link]),
            ("deferred", d[d.deferred]),
        ]:
            if z.empty:
                continue
            for stage in ["original", "window", "enhanced"]:
                known = z[stage].ne("unknown")
                agreement = z[stage].eq("correct") == z.same
                summary.append(
                    dict(
                        arm=arm,
                        subset=subset,
                        rule=stage,
                        relations=len(z),
                        known=known.sum(),
                        unknown=(~known).sum(),
                        agree=(agreement & known).sum(),
                        disagree=(~agreement & known).sum(),
                        same_unconfirmed=(z.same & ~known).sum(),
                    )
                )
    return pd.DataFrame(summary)


def audit(base, page, answers):
    groups, rows, states = verify(base, page, answers)
    data = cohorts(base)
    events = []
    relations = []
    for k, t in enumerate(groups):
        g = t.iloc[0]
        x = data[g.node][1]
        ref = x[(x.seq == g.seq) & (x.new == g.target)].set_index("old").loc[t.other]
        require(
            len(ref) == len(t) and ref.eligible.all(), "Missing historical candidates"
        )
        ids = [j for j, r in enumerate(rows) if r["k"] == k]
        require(len(ids) in (2, 3), "Bad pass count")
        a, h, f = [rows[j] for j in (ids[0], ids[1], ids[-1])]
        p, q, z = [states[j] for j in (ids[0], ids[1], ids[-1])]
        # These checks limit the supplementary audit to the observed form.
        require(
            all(r["target"] in ("vehicle", "shift") for r in (a, h, f))
            and all(
                identity(y) in ("same", "different")
                for r in (h, f)
                for y in r["labels"]
            ),
            "Keep nonvehicles and indeterminacy separate if expanding the cohort",
        )
        pa, pb = p[1], q[1]
        require(
            [(j in r["seen"]) for r in (a, h, f) for j in range(len(t))]
            == [(y is not None) for r in (a, h, f) for y in r["labels"]],
            "Display coverage mismatch",
        )
        masks = [i for i, y in enumerate(a["labels"]) if y is None]
        s = opportunity(ref, f["labels"], f["target"], "score")
        c = opportunity(ref, f["labels"], f["target"], "joint")
        events.append(
            dict(
                arm=g.arm,
                pair=g.pair,
                seq=g.seq,
                position=g.group,
                changed=g.changed,
                ms=sum(rows[j]["active"] for j in ids),
                events=1,
                redo=len(ids) - 2,
                initial_qa_choice_change=pa != pb,
                initial_final_choice_change=pa != z[1],
                target_disagreement=a["target"] != h["target"],
                selected_disagreement=pa is not None
                and pa == pb
                and a["labels"][pa] != h["labels"][pb],
                redo_agrees_initial=len(ids) == 3 and z == p,
                redo_agrees_qa=len(ids) == 3 and z == q,
                multiple_same=sum(identity(y) == "same" for y in f["labels"]) > 1,
                all_references_known=ref.audit.ne("unknown").all(),
                early=bool(masks),
                omitted=len(masks),
                redo_labels=(len(ids) - 2) * len(t),
                provisional_labels=len(t) - len(masks),
                qa_labels=len(t),
                all_labels=sum(
                    sum(y is not None for y in rows[j]["labels"]) for j in ids
                ),
                score_deferrable=s,
                joint_deferrable=c,
            )
        )
        for stage, r in [("initial", a), ("qa", h), ("final", f)]:
            for j, v in enumerate(ref.itertuples()):
                y = identity(r["labels"][j])
                ss = v.audit == "correct"
                diff = v.audit in ("wrong", "returns")
                require(ss or diff or v.audit == "unknown", "Bad reference")
                relations.append(
                    dict(
                        arm=g.arm,
                        stage=stage,
                        was_omitted=j in masks,
                        edges=1,
                        answered=y is not None,
                        ref_same=ss,
                        ref_different=diff,
                        ref_unknown=not (ss or diff),
                        same=y == "same",
                        different=y == "different",
                        human_uncertain=y == "uncertain",
                        same_supported=y == "same" and ss,
                        different_supported=y == "different" and diff,
                        false_same=y == "same" and diff,
                        false_different=y == "different" and ss,
                        same_unknown=y == "same" and v.audit == "unknown",
                        same_older=y == "same" and v.skipped,
                        offset=(r["labels"][j] or "").endswith("_shift"),
                    )
                )
    v = pd.DataFrame(events)
    rel = pd.DataFrame(relations)
    exact, subsets = paired(v)
    event_sums = (
        v.drop(columns=["seq", "ms", "pair", "position", "changed"])
        .groupby("arm")
        .sum()
        .reset_index()
    )
    labels = (
        rel.drop(columns="was_omitted").groupby(["arm", "stage"]).sum().reset_index()
    )
    omitted = (
        rel.query("was_omitted and stage=='final'")
        .drop(columns="was_omitted")
        .groupby(["arm", "stage"])
        .sum()
        .reset_index()
    )
    return dict(
        compatibility=exact,
        subsets=subsets,
        events=event_sums,
        identity=labels,
        deferred=omitted,
        followup=followup(base, groups, rows, states, data),
    )


if __name__ == "__main__":
    p = ArgumentParser()
    for k in ["base", "page", "answers", "out"]:
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(audit(a.base, a.page, a.answers), a.out)
