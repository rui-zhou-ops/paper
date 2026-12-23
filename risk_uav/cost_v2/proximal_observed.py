"""Replay real, matched, three-way reviews. No generation or imputation of responses."""

from pathlib import Path
from argparse import ArgumentParser
from itertools import combinations
from tempfile import TemporaryDirectory
import json
from proximal_review import tag, build
from proximal_trial import select, read_trial
from proximal_history import require, pd, np, write

TARGET = {"vehicle", "shift", "other", "uncertain"}
ANSWERS = {"same", "different", "same_shift", "different_shift", "other", "uncertain"}


def valid(a, y):
    return a in TARGET and (y in ANSWERS if a in ("vehicle", "shift") else y is None)


def verify(base, page, answers):
    v = read_trial(base)
    pd.testing.assert_frame_equal(v, select(base), check_dtype=False)
    with TemporaryDirectory() as folder:
        regenerated = Path(folder) / "local.html"
        build(base, regenerated)
        require(regenerated.read_bytes() == page.read_bytes(), "Page changed")
    raw = json.loads(answers.read_text(encoding="utf-8-sig"))
    require(raw["tag"] == tag() and len(raw["rows"]) == len(v) == 48, "Wrong export")
    rows = []
    for t, z in zip(v.itertuples(), raw["rows"], strict=True):
        require(
            z["item"] == t.item and len(z["choices"]) == 1, "Order or response count"
        )
        for field in ("done", "auto", "covered", "closed", "expanded"):
            require(type(z[field]) is bool, "Invalid flags")
        for field in (
            "active",
            "detail",
            "wall",
            "pauses",
            "full",
            "edits",
            "context",
            "restores",
        ):
            require(type(z[field]) is int and z[field] >= 0, "Negative counts")
        require(z["wall"] >= z["active"] >= z["detail"], "Invalid timer")
        if t.position == 1:
            closed = z["closed"]
        a = z["target"]
        y = z["choices"][0]
        if z["auto"]:
            require(t.arm == "adaptive", "Unexpected expansion")
        if z["closed"] or z["restores"]:
            require(t.arm == "adaptive" and t.position == 1, "Invalid closure")
        if z["closed"]:
            require(a == "other", "Closure without nonvehicle answer")
        require(z["covered"] == (closed and t.position > 1), "Mismatched closure")
        if z["covered"]:
            require(
                not z["done"]
                and z["active"] == 0
                and a is None
                and y is None
                and z["first"] is None,
                "Invented answer",
            )
        else:
            r = z["first"]
            require(
                z["done"] and valid(a, y) and valid(r["target"], r["answer"]),
                "Unfinished response",
            )
            require(
                type(r["active"]) is int and 0 < r["active"] <= z["active"],
                "Submission timer",
            )
        rows.append(
            dict(
                yellow=a,
                blue=y,
                initial=z["first"]["target"] if z["first"] else None,
                commit=z["first"]["active"] if z["first"] else 0,
                **{
                    f: z[f]
                    for f in (
                        "active",
                        "detail",
                        "wall",
                        "pauses",
                        "full",
                        "edits",
                        "context",
                        "auto",
                        "covered",
                        "closed",
                        "restores",
                    )
                },
            )
        )
    d = pd.concat([v, pd.DataFrame(rows)], axis=1)
    refs = []
    anchors = []
    for i in sorted(d.node.unique()):
        refs.append(pd.read_csv(base / "history" / f"y{i}.csv"))
        anchors.append(
            pd.read_csv(base / "history" / f"a{i}.csv").query("side=='head'")
        )
    d = d.merge(
        pd.concat(refs).rename(columns={"new": "target", "old": "other"}),
        on=["seq", "target", "other"],
        validate="one_to_one",
    )
    d = d.merge(
        pd.concat(anchors).rename(columns={"track": "target"}),
        on=["seq", "target"],
        validate="many_to_one",
    )
    require(
        len(d) == 48 and not d.audit.eq("returns").any(), "Missing or invalid reference"
    )
    return d


def comparison(d):
    totals = (
        d.groupby(["pair", "group", "arm", "kind"], as_index=False)
        .active.sum()
        .sort_values(["pair", "group"])
    )
    first = d[d.position == 1].sort_values(["pair", "group"])
    early = totals.arm.eq("adaptive").to_numpy().reshape(8, 2)
    require(
        (early.sum(axis=1) == 1).all() and early[:, 0].sum() == 4,
        "Wrong paired randomization",
    )
    order = early[:, 0]
    output = []
    for scope, y in [
        ("group", totals.active.to_numpy()),
        ("first", first.commit.to_numpy()),
        ("remaining", totals.active.to_numpy() - first.commit.to_numpy()),
    ]:
        y = y.reshape(8, 2)

        def gap(assign):
            return np.where(assign, y[:, 0] - y[:, 1], y[:, 1] - y[:, 0])

        effects = gap(order)
        sums = [
            gap(np.isin(np.arange(8), ix)).sum() for ix in combinations(range(8), 4)
        ]
        tail = int((np.abs(sums) >= abs(effects.sum())).sum())
        u = y[early].sum() / 8000
        v = y[~early].sum() / 8000
        output.append(
            dict(
                scope=scope,
                pairs=8,
                adaptive_mean=u,
                ordinary_mean=v,
                delta=effects.sum() / 8000,
                percent=100 * (u - v) / v if v else np.nan,
                faster=(effects < 0).sum(),
                median_delta=np.median(effects) / 1000,
                tail=tail,
                paths=len(sums),
                exact_p=tail / len(sums),
            )
        )
    return pd.DataFrame(output)


def summarize(base, page, answers):
    d = verify(base, page, answers)
    times = []
    quality = []
    by_kind = []
    for arm, x in d.groupby("arm"):
        first = x[x.position.eq(1)]
        times.append(
            dict(
                arm=arm,
                groups=len(first),
                assigned=len(x),
                viewed=(~x.covered).sum(),
                exempt=x.covered.sum(),
                closed=x.closed.sum(),
                restored=x.restores.sum(),
                active_s=x.active.sum() / 1000,
                wall_s=x.wall.sum() / 1000,
                first_s=first.commit.sum() / 1000,
                revisit_s=(x.active.sum() - x.commit.sum()) / 1000,
                expanded_s=x.detail.sum() / 1000,
                auto=x.auto.sum(),
                toggle=x.context.sum(),
                full=x.full.sum(),
                edits=x.edits.sum(),
                pauses=x.pauses.sum(),
                first_other=first.initial.eq("other").sum(),
                first_shift=first.initial.eq("shift").sum(),
                first_uncertain=first.initial.eq("uncertain").sum(),
                changed_groups=(x.groupby("group").yellow.nunique() > 1).sum(),
            )
        )
        yes = x.blue.isin(["same", "same_shift"])
        no = x.blue.isin(["different", "different_shift"])
        same = x.audit.eq("correct")
        wrong = x.audit.eq("wrong")
        unresolved = x.audit.eq("unknown")
        quality.append(
            dict(
                arm=arm,
                n=len(x),
                same=same.sum(),
                different=wrong.sum(),
                unknown=unresolved.sum(),
                accept=yes.sum(),
                reject=no.sum(),
                exempt=x.covered.sum(),
                yellow_other=x.yellow.eq("other").sum(),
                yellow_shift=x.yellow.eq("shift").sum(),
                yellow_uncertain=x.yellow.eq("uncertain").sum(),
                blue_other=x.blue.eq("other").sum(),
                blue_uncertain=x.blue.eq("uncertain").sum(),
                blue_shift=x.blue.str.endswith("_shift", na=False).sum(),
                agree=((yes & same) | (no & wrong)).sum(),
                false_accept=(yes & wrong).sum(),
                not_accepted=(same & ~yes).sum(),
                direct_missed=(x.direct & ~yes).sum(),
                possible_skip=(yes & x.skipped).sum(),
                unknown_accept=(yes & unresolved).sum(),
                closed_on_match=(x.closed & x.matched).sum(),
                missed_exempt=(x.covered & same).sum(),
                deferred=(
                    x.yellow.isin(["uncertain", "shift"])
                    | x.blue.isin(["uncertain", "same_shift", "different_shift"])
                    | x.covered
                ).sum(),
            )
        )
        for kind, g in x.groupby("kind"):
            by_kind.append(
                dict(
                    arm=arm,
                    kind=kind,
                    groups=g.group.nunique(),
                    n=len(g),
                    active_s=g.active.sum() / 1000,
                    exempt=g.covered.sum(),
                    first_other=g[g.position == 1].initial.eq("other").sum(),
                    same=g.audit.eq("correct").sum(),
                    wrong=g.audit.eq("wrong").sum(),
                    agree=(((yes & same) | (no & wrong)).loc[g.index]).sum(),
                    accepted_unknown=(yes & unresolved).loc[g.index].sum(),
                )
            )
    return dict(
        timing=pd.DataFrame(times),
        quality=pd.DataFrame(quality),
        paired=comparison(d),
        strata=pd.DataFrame(by_kind),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for f in ("base", "page", "answers", "out"):
        p.add_argument("--" + f, type=Path, required=True)
    args = p.parse_args()
    write(summarize(args.base, args.page, args.answers), args.out)
