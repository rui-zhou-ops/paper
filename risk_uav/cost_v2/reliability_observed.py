"""Verify the original export against the locked offline UI. Publish grouped summaries only."""

from argparse import ArgumentParser
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from reliability_review import build, tag
from reliability_tasks import read_trial, frozen
from reliability_source import Checked
from reliability_reference import supplemental
from unify_eval import assess, write, require, np, pd


def verify(base, page, answers):
    trial = read_trial(base)["trial"].sort_values("item")
    with TemporaryDirectory() as tmp:
        copy = Path(tmp) / "task.html"
        build(base, copy)
        require(page.read_bytes() == copy.read_bytes(), "Different page")
    raw = json.loads(answers.read_text(encoding="utf-8-sig"))
    require(
        raw.get("tag") == tag() and len(raw["rows"]) == trial.item.nunique() == 32,
        "Mismatched trial",
    )
    rows = []
    for task, r in zip(trial.itertuples(), raw["rows"], strict=True):
        require(
            r["item"] == task.item
            and isinstance(r["choices"], list)
            and len(r["choices"]) == 1,
            "Wrong item",
        )
        require(
            all(
                type(r[k]) is int and r[k] >= 0
                for k in ["active", "wall", "pauses", "edits"]
            )
            and 0 < r["active"] <= r["wall"],
            "Invalid time",
        )
        require(r["target"] in ["vehicle", "other", "uncertain"], "Invalid target")
        opts = (
            ["same", "different", "other", "uncertain"]
            if r["target"] == "vehicle"
            else ["na"]
        )
        require(r["choices"][0] in opts, "Invalid choice")
        require(type(r["reused"]) is bool, "Invalid carry flag")
        if r["reused"]:
            require(
                task.position == 2
                and task.ui == "reuse"
                and rows[-1]["valid"] == "vehicle",
                "Invalid carry",
            )
        rows.append(
            dict(
                valid=r["target"],
                human=r["choices"][0],
                **{k: r[k] for k in ("active", "wall", "edits", "pauses", "reused")}
            )
        )
    v = pd.concat([trial.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    v["role"] = np.where(v.focus.gt(0), "overlap", "link")
    return v


def paired(v):
    out = []
    for scope, g in [
        ("both", v),
        ("first", v[v.position == 1]),
        ("second", v[v.position == 2]),
    ]:
        by = g.groupby(["pair", "ui"]).active.sum().unstack()
        require(
            set(by.columns) == {"repeat", "reuse"}
            and len(by) == 8
            and by.notna().all(axis=None)
            and g.groupby(["pair", "ui"]).size().eq(2 if scope == "both" else 1).all(),
            "Missing arm",
        )
        delta = (by.reuse - by.repeat).to_numpy(dtype=np.int64)
        swaps = np.array(list(product([-1, 1], repeat=len(delta)))) @ delta
        tail = (abs(swaps) >= abs(delta.sum())).sum()
        out.append(
            dict(
                scope=scope,
                pairs=len(by),
                faster=(delta < 0).sum(),
                delta_s=delta.sum() / 1000,
                average_s=delta.mean() / 1000,
                median_s=np.median(delta) / 1000,
                percent=100 * delta.sum() / by.repeat.sum(),
                tail=tail,
                swaps=len(swaps),
                swap_p=tail / len(swaps),
                omit_one_min_s=(delta.sum() - delta.max()) / 1000,
                omit_one_max_s=(delta.sum() - delta.min()) / 1000,
            )
        )
    return pd.DataFrame(out)


def summarize(base, page, answers):
    v = verify(base, page, answers)
    t = frozen(base)
    ref, _, _, dup, _ = assess(base, t, base, open_checked=Checked)
    extra = supplemental(base, t, ref, dup)
    truth = {("link", r.seq, r.new, r.old): r.audit for r in ref.itertuples()}
    truth.update({("overlap", r.seq, r.a, r.b): r.audit for r in dup.itertuples()})
    additional = {
        (r.role, r.seq, r.i, r.j): r.extra
        for r in extra.itertuples()
        if r.original == "unknown"
    }
    keys = [
        (
            r.role,
            r.seq,
            *(sorted([r.target, r.other]) if r.focus else [r.target, r.other]),
        )
        for r in v.itertuples()
    ]
    v["audit"] = [truth[k] for k in keys]
    v["extra"] = [additional.get(k, "unknown") for k in keys]
    timing = []
    quality = []
    for ui, g in v.groupby("ui"):
        mismatch = g.groupby("pair").valid.nunique().gt(1).sum()
        for scope, d in [
            ("both", g),
            ("first", g[g.position == 1]),
            ("second", g[g.position == 2]),
        ]:
            timing.append(
                dict(
                    ui=ui,
                    scope=scope,
                    pages=len(d),
                    active_s=d.active.sum() / 1000,
                    wall_s=d.wall.sum() / 1000,
                    median_s=d.active.median() / 1000,
                    pauses=d.pauses.sum(),
                    edits=d.edits.sum(),
                    prefilled=d.reused.sum(),
                    corrected=(d.reused & d.valid.ne("vehicle")).sum(),
                    invalid=d.valid.eq("other").sum(),
                    uncertain=d.valid.eq("uncertain").sum(),
                    inconsistent_groups=mismatch if scope == "both" else np.nan,
                )
            )
        for role, d in [("all", g), *g.groupby("role")]:
            same = d.audit.eq("correct")
            wrong = d.audit.eq("wrong")
            hit = d.human.eq("same")
            no = d.human.eq("different")
            more = d.extra.eq("correct")
            other = d.extra.eq("wrong")
            quality.append(
                dict(
                    ui=ui,
                    role=role,
                    n=len(d),
                    same=same.sum(),
                    different=wrong.sum(),
                    unknown=d.audit.eq("unknown").sum(),
                    returns=d.audit.eq("returns").sum(),
                    agree=((hit & same) | (no & wrong)).sum(),
                    wrong_accept=(hit & wrong).sum(),
                    missed=(same & ~hit).sum(),
                    accepted=hit.sum(),
                    rejected=no.sum(),
                    unknown_accept=(hit & d.audit.eq("unknown")).sum(),
                    unavailable=d.human.eq("na").sum(),
                    invalid=d.human.eq("other").sum(),
                    uncertain=d.human.eq("uncertain").sum(),
                    added_same=more.sum(),
                    added_different=other.sum(),
                    extra_agree=((hit & more) | (no & other)).sum(),
                    extra_wrong_accept=(hit & other).sum(),
                    extra_missed=(~hit & more).sum(),
                )
            )
    return dict(
        timing=pd.DataFrame(timing), quality=pd.DataFrame(quality), paired=paired(v)
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ["base", "page", "answers", "out"]:
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers), a.out)
