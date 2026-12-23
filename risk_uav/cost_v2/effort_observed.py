"""Audit real sequential allocations and evaluate locked time forecasts on unseen pages."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import json
from effort_exact import effects, quarter
from effort_trial import read_trial
from effort_review import build, tag
from effort_freeze import frozen, evidence, write, np, pd, require
from effort_model import history, features, previous, forecast, metrics
from multiframe_observed import quality
from multiframe_feedback import support


def valid_choice(target, choice):
    if target in ["other", "uncertain"]:
        return choice == "na"
    return target in ["vehicle", "shift"] and choice in [
        "same",
        "different",
        "same_shift",
        "different_shift",
        "other",
        "uncertain",
    ]


def verify(base, page, answers):
    v = read_trial(base)["trial"].sort_values("item")
    with TemporaryDirectory() as folder:
        copy = Path(folder) / "page.html"
        build(base, copy)
        require(copy.read_bytes() == page.read_bytes(), "Page changed")
    raw = json.loads(answers.read_text(encoding="utf-8-sig"))
    require(raw["tag"] == tag() and len(raw["rows"]) == len(v) == 48, "Unmatched trial")
    length = frozen(base)["spans"].set_index(["seq", "track"]).length
    balance = Counter()
    rows = []
    groups = []
    last = 0
    for task, r in zip(v.itertuples(), raw["rows"], strict=True):
        require(
            task.item == r["item"]
            and len(r["choices"]) == 1
            and valid_choice(r["target"], r["choices"][0]),
            "Invalid answer",
        )
        counts = ["active", "wall", "edits", "pauses", "context"]
        require(
            all(type(r[k]) is int and r[k] >= 0 for k in counts)
            and 0 < r["active"] <= r["wall"]
            and type(r["reused"]) is bool,
            "Timer",
        )
        if task.position == 1:
            f, d = r["first"], r["draw"]
            require(
                r["shown"] is None
                and not r["reused"]
                and f["step"] == 1
                and d["step"] == 2,
                "Premature assignment",
            )
            require(
                last <= f["at"] <= d["at"]
                and type(f["active"]) is int
                and 0 < f["active"] <= r["active"],
                "Bad first commit",
            )
            require(
                f["target"] in ["vehicle", "shift", "other", "uncertain"]
                and (
                    f["target"] not in ["vehicle", "shift"]
                    or valid_choice(f["target"], f["answer"])
                ),
                "No committed answer",
            )
            layer = "short" if length.loc[task.seq, task.target] < 5 else "regular"
            if f["target"] != "vehicle":
                layer = "flagged"
            layer += "-long" if f["active"] >= 6000 else "-quick"
            require(
                layer == f["stratum"]
                and balance[layer] == d["balance"]
                and quarter(balance[layer]) == d["quarter"],
                "Wrong propensity",
            )
            require(
                type(d["ticket"]) is int
                and 0 <= d["ticket"] < 256
                and d["reuse"] is (d["ticket"] < 64 * d["quarter"]),
                "Invalid draw",
            )
            balance[layer] += 1 if d["reuse"] else -1
            arm = "reuse" if d["reuse"] else "repeat"
            first = r
        else:
            require(
                r["first"] is None
                and r["draw"] is None
                and r["shown"]["step"] == 3
                and r["shown"]["at"] >= d["at"],
                "Bad treatment sequence",
            )
            last = r["shown"]["at"]
            require(
                not r["reused"] or (d["reuse"] and first["target"] == "vehicle"),
                "Invalid prefill",
            )
            groups.append(
                dict(
                    pair=task.pair,
                    kind=task.kind,
                    seq=task.seq,
                    ui=arm,
                    reuse=d["reuse"],
                    stratum=layer,
                    quarter=d["quarter"],
                    committed=f["active"],
                    initial=f["target"],
                    revision=first["active"] - f["active"],
                    changed=first["target"] != f["target"],
                    prefill=r["reused"],
                    corrected=r["reused"] and r["target"] != "vehicle",
                    second_ms=r["active"],
                    total_ms=first["active"] + r["active"],
                    consistent=first["target"] == r["target"],
                )
            )
        rows.append(
            dict(
                ui=arm,
                valid=r["target"],
                human=r["choices"][0],
                reused=r["reused"],
                **{k: r[k] for k in counts}
            )
        )
    return pd.concat(
        [v.drop(columns="ui").reset_index(drop=True), pd.DataFrame(rows)], axis=1
    ), pd.DataFrame(groups)


def prediction(base, v, g):
    initial = v.copy()
    for r in g.itertuples():
        k = (initial.pair == r.pair) & (initial.position == 1)
        initial.loc[k, "active"] = r.committed
        initial.loc[k, "valid"] = r.initial
    x = previous(features(base, frozen(base), v), initial)
    target = forecast(history(base), x)
    locked = read_trial(base)["potential"]
    selected = (
        locked.merge(v[["item", "ui"]], on="item")
        .query("ui==option")
        .sort_values("item")
    )
    require(len(selected) == 48, "Missing forecasts")
    for col in locked.columns:
        if col not in ["seq", "option"]:
            require(
                np.allclose(selected[col], target[col], rtol=1e-10, atol=1e-10),
                "Changed pre-task prediction",
            )
    target["seconds"] = v.active.to_numpy() / 1000
    return target


def times(v, g):
    rows = []
    for ui, q in v.groupby("ui"):
        # Pool the time fields over an arm, avoiding singleton or inferable page times.
        for kind, x in [("all", q)]:
            sub = g[g.pair.isin(x.pair)]
            rows.append(
                dict(
                    ui=ui,
                    cohort=kind,
                    groups=len(sub),
                    pages=len(x),
                    active_s=x.active.sum() / 1000,
                    wall_s=x.wall.sum() / 1000,
                    commit_s=sub.committed.sum() / 1000,
                    revisit_s=sub.revision.sum() / 1000,
                    second_s=sub.second_ms.sum() / 1000,
                    second_mean_s=sub.second_ms.mean() / 1000,
                    mean_group_order=sub.pair.mean(),
                    changed_first=sub.changed.sum(),
                    eligible=sub.initial.eq("vehicle").sum(),
                    prefilled=sub.prefill.sum(),
                    corrected=sub.corrected.sum(),
                    inconsistent=(~sub.consistent).sum(),
                    yellow_other=x.valid.eq("other").sum(),
                    yellow_shift=x.valid.eq("shift").sum(),
                    yellow_uncertain=x.valid.eq("uncertain").sum(),
                    pauses=x.pauses.sum(),
                    edits=x.edits.sum(),
                    context=x.context.sum(),
                )
            )
    return pd.DataFrame(rows)


def summarize(base, page, answers):
    v, g = verify(base, page, answers)
    pred = prediction(base, v, g)
    ref = evidence(base)[0]
    links = ref[ref.role.eq("link")].rename(columns={"i": "target", "j": "other"})
    v = v.merge(links, on=["seq", "target", "other"], validate="one_to_one")
    require(len(v) == 48 and not v.original.eq("returns").any(), "Wrong reference set")
    q = []
    for label, x in [("both", v), ("second", v[v.position.eq(2)])]:
        summary=quality(x)
        q.append(summary[summary.cohort.eq("all")].assign(scope=label))
    random = g.groupby("stratum", as_index=False).agg(
        groups=("pair", "size"), reuse=("reuse", "sum"), prefill=("prefill", "sum")
    )
    random["repeat"] = random.groups - random.reuse
    return dict(
        timing=times(v, g),
        efficacy=effects(g),
        quality=pd.concat(q, ignore_index=True),
        strata=random,
        validation=metrics(pred, "held_out"),
        support=support(v),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "page", "answers", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers), a.out)
