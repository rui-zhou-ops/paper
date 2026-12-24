"""Post-export diagnostics for node 25. The frozen primary scoring is unchanged."""

from argparse import ArgumentParser
from pathlib import Path
import numpy as np
import pandas as pd

from expanded_observed import LEVELS, STAGES, validate, identity, decision, outstanding
from expanded_eval import scored, write
from expanded_reference import extend_reference
from expanded_trial import trial, require


def signed_tail(delta):
    """Cross-check using the full signed-sum distribution, including ties."""
    d = np.asarray(delta)
    require(
        0 < len(d) <= 48 and np.issubdtype(d.dtype, np.integer), "Invalid differences"
    )
    mass = np.array([1], dtype=np.int64)
    for gap in sorted(abs(int(v)) for v in d):
        step = np.zeros(len(mass) + 2 * gap, dtype=np.int64)
        step[: len(mass)] += mass
        step[2 * gap :] += mass
        mass = step
    paths = 1 << len(d)
    require(mass.sum() == paths, "Sign count")
    radius = abs(int(d.sum()))
    center = len(mass) // 2
    inside = mass[center - radius + 1 : center + radius].sum() if radius else 0
    return paths - int(inside), paths


def sensitivity(events):
    keys = ["rank", "ending", "check"]
    rows = []
    for key, (factor, low, high) in zip(keys, LEVELS, strict=True):
        by = ["block"] + [k for k in keys if k != key]
        m = events.pivot(index=by, columns=key, values="total")
        d = m[high] - m[low]
        sizes = d.groupby(level="block").size()
        require(
            len(sizes) == 12 and sizes.eq(4).all() and d.notna().all(),
            "Incomplete pairs",
        )
        tail, paths = signed_tail(d)
        omit = (d.sum() - d.groupby(level="block").sum()) / (len(d) - sizes) / 1000
        rows.append(
            dict(
                factor=factor,
                pairs=len(d),
                tail=tail,
                paths=paths,
                mean_s=d.mean() / 1000,
                pair_sd_s=d.std(ddof=1) / 1000,
                omit_block_min_s=omit.min(),
                omit_block_max_s=omit.max(),
                omit_block_negative=int((omit < 0).sum()),
            )
        )
    return pd.DataFrame(rows)


def inspect_case(group, visits, refs):
    first, qa, final = visits[0], visits[1], visits[max(visits)]
    z = group.iloc[0]
    rank, ending = z.arm.split("_")
    prior = decision(group, first, True)[0]
    k = decision(group, final, False)[0]
    chosen = refs[k] if k is not None else None
    unresolved = outstanding(group, final)
    deferred = [
        j
        for j, y in enumerate(first["labels"])
        if y is None and first["target"] == "vehicle"
    ]
    # This is compatibility with the final QA labels, not a record of attention or exposure.
    normal = qa["target"] == "vehicle" and len(group) >= 2
    bulk_compatible = normal and qa["labels"].count("different") >= 2
    direct = [j for j, x in enumerate(refs) if x.direct]
    missed = bool(direct) and k not in direct
    skip = bool(chosen and chosen.skipped)
    conflict = bool(chosen and chosen.audit == "unknown" and chosen.limited == "wrong")
    wrong = bool(chosen and chosen.audit in ("wrong", "returns"))
    # Count once per case even when several reasons for an independent check coincide.
    flagged = unresolved or missed or skip or conflict or wrong
    flipped = any(
        {identity(x), identity(y)} == {"same", "different"}
        for x, y in zip(first["labels"], qa["labels"], strict=True)
    )
    disagreement = bool(
        first["target"] != qa["target"]
        or any(
            x is not None and y is not None and x != y
            for x, y in zip(first["labels"], qa["labels"], strict=True)
        )
    )
    require(disagreement == (2 in visits), "Rework mismatch")
    fields = dict(
        session=z.session,
        block=z.block,
        rank=rank,
        ending=ending,
        check=z.check,
        events=1,
        deferred=len(deferred),
        deferred_same=sum(identity(final["labels"][j]) == "same" for j in deferred),
        deferred_chosen=k in deferred,
        early=bool(deferred),
        normal_qa=normal,
        compatible=bulk_compatible,
        offered_condition=z.check == "batch" and normal,
        compatible_assigned=z.check == "batch" and bulk_compatible,
        used=bool(qa["bulk"]),
        redo=2 in visits,
        identity_flip=flipped,
        pending=3 in visits,
        redo_and_pending=2 in visits and 3 in visits,
        open=unresolved,
        open_chosen=unresolved and k is not None,
        changed=k != prior,
        added=k is not None and prior is None,
        removed=k is None and prior is not None,
        switched=k is not None and prior is not None and k != prior,
        other_candidate=final["labels"].count("other"),
        direct_available=bool(direct),
        missed=missed,
        missed_without_choice=missed and k is None,
        missed_but_same=missed
        and any(identity(final["labels"][j]) == "same" for j in direct),
        missed_deferred=missed and any(j in deferred for j in direct),
        chosen=k is not None,
        direct=k in direct,
        skip=skip,
        skip_with_direct=skip and bool(direct),
        chosen_unknown=bool(chosen and chosen.audit == "unknown"),
        conflict=conflict,
        conflict_with_direct=conflict and bool(direct),
        flagged=flagged,
        flagged_chosen=flagged and k is not None,
        unknown_unflagged=bool(chosen and chosen.audit == "unknown" and not flagged),
        clean_direct=k in direct and not unresolved,
        total=sum(r["active"] for r in visits.values()),
    )
    for step, name in enumerate(STAGES):
        fields[name + "_ms"] = visits[step]["active"] if step in visits else 0
    return fields


def audit(base, pages, answers):
    t, _, x = scored(base)
    links, _ = extend_reference(base, t)
    keys = ["seq", "new", "old"]
    joint = x[keys + ["audit", "skipped", "direct"]].merge(
        links[keys + ["original", "limited"]], on=keys, validate="one_to_one"
    )
    require(
        len(joint) == len(x) and joint.audit.equals(joint.original),
        "Reference mismatch",
    )
    lookup = {(r.seq, r.new, r.old): r for r in joint.itertuples()}
    rows = []
    for i in sorted(trial(base).session.unique()):
        stem = f"node25-review-{i}"
        groups, visits = validate(
            base, pages / (stem + ".html"), answers / (stem + ".json"), int(i)
        )
        for group, history in zip(groups, visits, strict=True):
            refs = [lookup[r.seq, r.target, r.other] for r in group.itertuples()]
            rows.append(inspect_case(group, history, refs))
    data = pd.DataFrame(rows)
    require(
        len(data) == 96 and data.groupby("session").size().tolist() == [32] * 3,
        "Incomplete study",
    )
    cols = list(
        data.columns[data.columns.get_loc("events") : data.columns.get_loc("total")]
    )
    flow = []
    for name, g in [
        ("all", data),
        ("full", data[data.ending == "full"]),
        ("stop", data[data.ending == "stop"]),
        ("actually_deferred", data[data.early]),
        ("stop_without_deferral", data[(data.ending == "stop") & ~data.early]),
        ("single", data[data.check == "single"]),
        ("batch", data[data.check == "batch"]),
    ]:
        flow.append(dict(subset=name, **g[cols].sum().astype(int).to_dict()))
    clocks = ["total"] + [s + "_ms" for s in STAGES]
    agg = data.groupby(["session", "ending"])[["events", *clocks]].sum()
    agg[clocks] = agg[clocks] / 1000
    agg = agg.rename(columns={k: k.removesuffix("_ms") + "_s" for k in clocks})
    return dict(
        flow=pd.DataFrame(flow),
        sessions=agg.reset_index(),
        sensitivity=sensitivity(data),
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ["base", "pages", "answers", "out"]:
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    write(audit(args.base, args.pages, args.answers), args.out)
