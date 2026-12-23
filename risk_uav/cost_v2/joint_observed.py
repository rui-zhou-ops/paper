"""Replay one complete node 17 export and keep per-item data private."""

from argparse import ArgumentParser
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from joint_review import build, validate, read_trial, inputs
from joint_eval import held_reference, PAIR, VIDEOS, require, np, pd, write


def load_study(base, page, answers, archive):
    with TemporaryDirectory() as tmp:
        replay = Path(tmp) / "review.html"
        build(base, replay)
        require(page.read_bytes() == replay.read_bytes(), "Mismatched offline page")
    responses = validate(base, answers)
    trial = read_trial(base)
    items = trial["trial"].merge(
        pd.DataFrame(responses), on="item", validate="one_to_one"
    )
    opts = trial["options"].merge(items, on="item", validate="many_to_one")
    opts["human"] = [r.choices[r.rank - 1] for r in opts.itertuples()]
    refs = []
    for arm, t in inputs(base).items():
        folder = base if arm == "primary" else base / arm
        refs.append(
            held_reference(t["roster"], folder / "front", archive, VIDEOS).assign(
                arm=arm
            )
        )
    v = opts.merge(
        pd.concat(refs, ignore_index=True), on=["arm", *PAIR], validate="one_to_one"
    )
    require(len(v) == len(opts), "Missing assessment")
    require(v.groupby("item").size().eq(items.set_index("item").n).all(), "Wrong size")
    require(
        v.groupby("item").optional.sum().eq(items.set_index("item").folded).all(),
        "Wrong optional group",
    )
    return items, v


def summarize(base, page, answers, archive):
    items, v = load_study(base, page, answers, archive)
    timing = []
    accuracy = []
    paired = []
    for cohort in ["primary", "dense", "pooled"]:
        d = items if cohort == "pooled" else items[items.arm == cohort]
        differences = d.pivot(index="pair", columns="ui", values="active")
        delta = (differences["fold"] - differences.full).to_numpy()
        require(np.isfinite(delta).all(), "Incomplete pair")
        swaps = np.array(list(product([-1, 1], repeat=len(delta)))) @ delta
        paired.append(
            dict(
                cohort=cohort,
                pairs=len(delta),
                faster=(delta < 0).sum(),
                delta_s=delta.sum() / 1000,
                mean_delta_s=delta.mean() / 1000,
                median_delta_s=np.median(delta) / 1000,
                swap_p=(abs(swaps) >= abs(delta.sum())).mean(),
            )
        )
        for ui, r in d.groupby("ui"):
            g = v[v.item.isin(r.item)]
            timing.append(
                dict(
                    cohort=cohort,
                    ui=ui,
                    pages=len(r),
                    candidates=len(g),
                    opened=r.opened.sum(),
                    active_s=r.active.sum() / 1000,
                    wall_s=r.wall.sum() / 1000,
                    median_s=r.active.median() / 1000,
                    pauses=r.pauses.sum(),
                    edits=r.edits.sum(),
                    invalid_targets=r.target.eq("other").sum(),
                    uncertain_targets=r.target.eq("uncertain").sum(),
                )
            )
            same = g.audit.eq("correct")
            different = g.audit.eq("wrong")
            hit = g.human.eq("same")
            no = g.human.eq("different")
            known = same | different
            available = set(g.loc[same, "item"])
            recovered = set(g.loc[same & hit, "item"])
            require(len(g) == r.n.sum(), "Incomplete relation accounting")
            accuracy.append(
                dict(
                    cohort=cohort,
                    ui=ui,
                    pages_with_same=len(available),
                    pages_recovered=len(recovered),
                    pages_without_match=len(available - recovered),
                    pages_accepting_wrong=g.loc[hit & different, "item"].nunique(),
                    pages_accepting_unconfirmed=g.loc[hit & ~known, "item"].nunique(),
                    relations=len(g),
                    same=same.sum(),
                    different=different.sum(),
                    unknown=g.audit.eq("unknown").sum(),
                    returns=g.audit.eq("returns").sum(),
                    explicit_right=((hit & same) | (no & different)).sum(),
                    explicit_wrong=((hit & different) | (no & same)).sum(),
                    known_no_binary=(known & ~(hit | no)).sum(),
                    missed_same=(same & ~hit).sum(),
                    accepted=hit.sum(),
                    confirmed_accept=(hit & same).sum(),
                    wrong_accept=(hit & different).sum(),
                    unconfirmed_accept=(hit & ~known).sum(),
                    invalid_old=g.human.eq("other").sum(),
                    uncertain=g.human.eq("uncertain").sum(),
                    hidden=g.human.eq("hidden").sum(),
                    hidden_same=(g.human.eq("hidden") & same).sum(),
                    target_unavailable=g.human.eq("na").sum(),
                )
            )
    return dict(
        timing=pd.DataFrame(timing),
        quality=pd.DataFrame(accuracy),
        paired=pd.DataFrame(paired),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "page", "answers", "toolkit-zip", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers, a.toolkit_zip), a.out)
