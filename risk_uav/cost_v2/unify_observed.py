"""Replay only a complete authentic export, producing grouped counts and timers."""

from argparse import ArgumentParser
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from unify_review import build, tag
from unify_trial import read_trial, frozen
from unify_eval import assess, write, np, pd, require


def verify(base, page, answers):
    with TemporaryDirectory() as tmp:
        copy = Path(tmp) / "page.html"
        build(base, copy)
        require(page.read_bytes() == copy.read_bytes(), "Different offline page")
    raw = json.loads(answers.read_text(encoding="utf-8-sig"))
    trial = read_trial(base)["trial"]
    require(
        raw.get("tag") == tag() and len(raw["rows"]) == trial.item.nunique(),
        "Mismatched trial",
    )
    out = []
    for (item, g), r in zip(trial.groupby("item"), raw["rows"], strict=True):
        require(r["item"] == item and len(r["choices"]) == len(g), "Incomplete page")
        require(
            all(
                type(r[k]) is int and r[k] >= 0
                for k in ["active", "wall", "pauses", "edits"]
            )
            and 0 < r["active"] <= r["wall"],
            "Timer",
        )
        require(r["target"] in ["vehicle", "other", "uncertain"], "Invalid target")
        opts = (
            ["same", "different", "other", "uncertain"]
            if r["target"] == "vehicle"
            else ["na"]
        )
        require(all(v in opts for v in r["choices"]), "Invalid answer")
        out.append(
            g.sort_values("rank").assign(
                human=r["choices"],
                valid=r["target"],
                **{k: r[k] for k in ["active", "wall", "edits", "pauses"]}
            )
        )
    return pd.concat(out, ignore_index=True)


def summarize(base, page, answers, archive):
    v = verify(base, page, answers)
    ref, _, _, dup, _ = assess(base, frozen(base), archive)
    links = {(r.seq, r.new, r.old): r.audit for r in ref.itertuples()}
    groups = {(r.seq, r.a, r.b): r.audit for r in dup.itertuples()}
    v["audit"] = [
        (
            groups[r.seq, min(r.target, r.other), max(r.target, r.other)]
            if r.focus
            else links[r.seq, r.target, r.other]
        )
        for r in v.itertuples()
    ]
    v["role"] = np.where(v.focus.ne(0), "overlap", "link")
    pages = v.drop_duplicates("item")
    by = pages.groupby(["pair", "ui"]).active.sum().unstack()
    require(
        set(by.columns) == {"shared", "single"}
        and by.notna().all(axis=None)
        and v.groupby(["pair", "ui"]).size().eq(2).all(),
        "Missing arm",
    )
    delta = (by.shared - by.single).to_numpy()
    swaps = np.array(list(product([-1, 1], repeat=len(delta)))) @ delta
    paired = pd.DataFrame(
        [
            dict(
                pairs=len(by),
                faster=(delta < 0).sum(),
                delta_s=delta.sum() / 1000,
                average_s=delta.mean() / 1000,
                median_s=np.median(delta) / 1000,
                swap_p=(abs(swaps) >= abs(delta.sum())).mean(),
            )
        ]
    )
    times = []
    quality = []
    for ui, q in pages.groupby("ui"):
        g = v[v.ui == ui]
        times.append(
            dict(
                ui=ui,
                pages=len(q),
                relations=len(g),
                active_s=q.active.sum() / 1000,
                wall_s=q.wall.sum() / 1000,
                pauses=q.pauses.sum(),
                edits=q.edits.sum(),
                invalid=q.valid.eq("other").sum(),
                uncertain=q.valid.eq("uncertain").sum(),
            )
        )
        for role, d in [("all", g), *g.groupby("role")]:
            same = d.audit.eq("correct")
            wrong = d.audit.eq("wrong")
            hit = d.human.eq("same")
            no = d.human.eq("different")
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
                    unknown_accept=(hit & ~(same | wrong)).sum(),
                    unavailable=d.human.eq("na").sum(),
                    invalid=d.human.eq("other").sum(),
                    uncertain=d.human.eq("uncertain").sum(),
                )
            )
    return dict(
        timing=pd.DataFrame(times), quality=pd.DataFrame(quality), paired=paired
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "archive", "page", "answers", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers, a.archive), a.out)
