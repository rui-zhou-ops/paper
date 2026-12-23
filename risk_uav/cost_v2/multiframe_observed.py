"""Verify a real answer export and use the balanced treatment assignments for inference."""

import json
from itertools import combinations, product
from pathlib import Path
from argparse import ArgumentParser
from tempfile import TemporaryDirectory
from multiframe_review import tag, build
from multiframe_trial import read_trial, np, pd, require
from multiframe_eval import evidence, write


def verify(base, page, answers):
    with TemporaryDirectory() as folder:
        check = Path(folder) / "rebuild.html"
        build(base, check)
        require(check.read_bytes() == page.read_bytes(), "Different review page")
    raw = json.loads(answers.read_text(encoding="utf-8-sig"))
    t = read_trial(base)["trial"].sort_values("item")
    require(raw["tag"] == tag() and len(raw["rows"]) == len(t) == 48, "Wrong trial")
    out = []
    for task, r in zip(t.itertuples(), raw["rows"], strict=True):
        require(
            task.item == r["item"]
            and isinstance(r["choices"], list)
            and len(r["choices"]) == 1,
            "Missing item",
        )
        require(
            r["target"] in ["vehicle", "shift", "other", "uncertain"], "Invalid target"
        )
        options = (
            ["same", "different", "same_shift", "different_shift", "other", "uncertain"]
            if r["target"] in ["vehicle", "shift"]
            else ["na"]
        )
        require(r["choices"][0] in options, "Incompatible choice")
        counts = ["active", "wall", "edits", "pauses", "context"]
        require(
            all(type(r[k]) is int and r[k] >= 0 for k in counts)
            and 0 < r["active"] <= r["wall"],
            "Invalid timer",
        )
        require(type(r["reused"]) is bool, "Missing prefill flag")
        if r["reused"]:
            require(
                task.ui == "reuse"
                and task.position == 2
                and out[-1]["valid"] == "vehicle",
                "Invalid prefill",
            )
        out.append(
            dict(
                valid=r["target"],
                human=r["choices"][0],
                reused=r["reused"],
                **{k: r[k] for k in counts}
            )
        )
    v = pd.concat([t.reset_index(drop=True), pd.DataFrame(out)], axis=1)
    require(
        v.groupby(["ui", "pair"]).size().eq(2).all()
        and v.groupby("ui").item.mean().eq(24.5).all(),
        "Unbalanced",
    )
    return v


def assignments():
    # Signs apply to chronological differences. Every half must have three reuse-first pairs.
    half = [
        tuple(1 if i in q else -1 for i in range(6)) for q in combinations(range(6), 3)
    ]
    return np.asarray([a + b for a, b in product(half, repeat=2)], dtype=np.int64)


def infer(v):
    possible = assignments()
    first = v[v.item.mod(4).eq(1)].sort_values("pair")
    sign = np.where(first.ui.eq("reuse"), 1, -1)
    require((possible == sign).all(axis=1).sum() == 1, "Assignment outside design")
    data = v.pivot(index="pair", columns=["ui", "position"], values="active")
    one = (data["reuse", 1] - data["repeat", 1]).to_numpy()
    two = (data["reuse", 2] - data["repeat", 2]).to_numpy()
    out = []
    for scope, delta in [
        ("both", one + two),
        ("first", one),
        ("second", two),
        ("interaction", two - one),
    ]:
        diff = delta * sign
        totals = possible @ diff
        n = (abs(totals) >= abs(delta.sum())).sum()
        out.append(
            dict(
                scope=scope,
                pairs=len(delta),
                faster=(delta < 0).sum(),
                delta_s=delta.sum() / 1000,
                mean_s=delta.mean() / 1000,
                median_s=np.median(delta) / 1000,
                lower_delete_s=(delta.sum() - delta.max()) / 1000,
                upper_delete_s=(delta.sum() - delta.min()) / 1000,
                tail=n,
                permutations=len(totals),
                exact_p=n / len(totals),
            )
        )
    return pd.DataFrame(out)


def quality(v):
    rows = []
    for ui, q in v.groupby("ui"):
        for cohort, g in [("all", q), *q.groupby("kind")]:
            yes = g.human.isin(["same", "same_shift"])
            no = g.human.isin(["different", "different_shift"])
            same = g.original.eq("correct")
            wrong = g.original.eq("wrong")
            pending = g.original.eq("unknown")
            add = pending & g.enhanced.eq("correct")
            other = pending & g.enhanced.eq("wrong")
            rows.append(
                dict(
                    ui=ui,
                    cohort=cohort,
                    n=len(g),
                    same=same.sum(),
                    different=wrong.sum(),
                    unknown=pending.sum(),
                    accept=yes.sum(),
                    reject=no.sum(),
                    skip=g.human.eq("na").sum(),
                    uncertain=g.human.eq("uncertain").sum(),
                    blue_other=g.human.eq("other").sum(),
                    blue_shift=g.human.str.endswith("_shift").sum(),
                    agree=((yes & same) | (no & wrong)).sum(),
                    false_accept=(yes & wrong).sum(),
                    missed=(~yes & same).sum(),
                    pending_accept=(yes & pending).sum(),
                    added_same=add.sum(),
                    added_different=other.sum(),
                    extra_agree=((yes & add) | (no & other)).sum(),
                    extra_false_accept=(yes & other).sum(),
                    extra_missed=(~yes & add).sum(),
                )
            )
    return pd.DataFrame(rows)


def timing(v):
    rows = []
    for ui, q in v.groupby("ui"):
        for cohort, d in [("all", q), *q.groupby("kind")]:
            groups = d.groupby("pair")
            rows.append(
                dict(
                    ui=ui,
                    cohort=cohort,
                    groups=groups.ngroups,
                    pages=len(d),
                    mean_position=d.item.mean(),
                    active_s=d.active.sum() / 1000,
                    first_s=d[d.position == 1].active.sum() / 1000,
                    second_s=d[d.position == 2].active.sum() / 1000,
                    wall_s=d.wall.sum() / 1000,
                    median_group_s=groups.active.sum().median() / 1000,
                    pauses=d.pauses.sum(),
                    edits=d.edits.sum(),
                    context=d.context.sum(),
                    prefilled=d.reused.sum(),
                    corrected=(d.reused & d.valid.ne("vehicle")).sum(),
                    other=d.valid.eq("other").sum(),
                    shift=d.valid.eq("shift").sum(),
                    uncertain=d.valid.eq("uncertain").sum(),
                    other_groups=groups.valid.agg(lambda x: x.eq("other").all()).sum(),
                    inconsistent=groups.valid.nunique().ne(1).sum(),
                )
            )
    return pd.DataFrame(rows)


def sensitivity(v):
    out = []
    first = v[v.item.mod(4).eq(1)].set_index("pair").ui
    blocks = [("first_half", v[v.item <= 24]), ("second_half", v[v.item > 24])]
    for ui in ["repeat", "reuse"]:
        blocks.append((ui + "_first", v[v.pair.isin(first.index[first == ui])]))
    for name, d in [("all", v), *blocks, *v.groupby("kind")]:
        times = d.groupby(["pair", "ui"]).active.sum().unstack()
        diff = times.reuse - times.repeat
        out.append(
            dict(
                cohort=name,
                pairs=len(diff),
                repeat_s=times.repeat.sum() / 1000,
                reuse_s=times.reuse.sum() / 1000,
                delta_s=diff.sum() / 1000,
                percent=diff.sum() / times.repeat.sum() * 100,
                faster=(diff < 0).sum(),
            )
        )
    return pd.DataFrame(out)


def responses(base, page, answers):
    v = verify(base, page, answers)
    ref = evidence(base)[0]
    links = ref[ref.role.eq("link")].rename(columns={"i": "target", "j": "other"})
    v = v.merge(links, on=["seq", "target", "other"], validate="one_to_one")
    require(len(v) == 48 and not v.original.eq("returns").any(), "Wrong evidence")
    return v.sort_values("item")


def summarize(base, page, answers):
    v = responses(base, page, answers)
    return dict(
        timing=timing(v),
        quality=quality(v),
        paired=infer(v),
        sensitivity=sensitivity(v),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "page", "answers", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers), a.out)
