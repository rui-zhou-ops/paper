"""Replay the real node 16 validity check. Publish only grouped outcomes."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from attributes_review import build, validate, summarize, locked, json, pd, require
from attributes_eval import cost_seconds, write, PAIR, VIDEOS
from attributes_model import endpoints


def observed(root, answers, page):
    obj = json.loads(answers.read_text(encoding="utf-8-sig"))
    with TemporaryDirectory() as out:
        generated = Path(out) / "trial.html"
        build(root, generated)
        require(
            generated.read_bytes() == page.read_bytes(),
            "Review page differs from frozen inputs",
        )
    t = locked(root / "locked")
    v = validate(obj, t["pilot"])
    agg = summarize(t, obj)
    w = endpoints(root / "wide", root / "front", VIDEOS)
    v["wide"] = [w[r.seq, r.track, r.side].weak for r in v.itertuples()]
    flags = []
    for name, mask in {
        "original": v.weak,
        "wider": v.wide,
        "both": v.weak & v.wide,
    }.items():
        for level in (False, True):
            z = v[mask.eq(level)]
            flags.append(
                dict(
                    view=name,
                    flagged=level,
                    n=len(z),
                    vehicle=z.answer.eq("vehicle").sum(),
                    other=z.answer.eq("other").sum(),
                    uncertain=z.answer.eq("uncertain").sum(),
                )
            )
    edges = t["attributes"]
    role = []
    for name, k in [("head", "new"), ("tail", "old")]:
        z = v[v.side == name]
        role.append(
            dict(
                side=name,
                n=len(z),
                other=int(z.answer.eq("other").sum()),
                uncertain=int(z.answer.eq("uncertain").sum()),
            )
        )
    timing = []
    for name, z in (("total", v), ("weak", v[v.weak]), ("pass", v[~v.weak])):
        bad = z[z.answer.eq("other")]
        mask = pd.Series(False, index=edges.index)
        for r in bad.itertuples():
            col = "new" if r.side == "head" else "old"
            mask |= edges.seq.eq(r.seq) & edges[col].eq(r.track)
        affected = edges.loc[mask, PAIR]
        overlap = t["automatic"].merge(affected, on=PAIR, validate="many_to_one")
        elapsed = z.active.sum() / 1000
        timing.append(
            dict(
                group=name,
                n=len(z),
                other=len(bad),
                active_s=elapsed,
                wall_s=z.wall.sum() / 1000,
                edits=z.edits.sum(),
                pauses=z.pauses.sum(),
                mean_s=elapsed / len(z),
                median_s=z.active.median() / 1000,
                touched_pairs=len(affected),
                touched_events=affected.groupby(["seq", "new"]).ngroups,
                **{
                    m: overlap.method.eq(m).sum()
                    for m in ["fixed2", "score", "fusion", "combined"]
                },
                reference_s=len(affected) * cost_seconds(),
                break_even_checks=elapsed / cost_seconds()
            )
        )
    return dict(
        validation=agg,
        diagnostic_scales=pd.DataFrame(flags),
        role=pd.DataFrame(role),
        time_cost=pd.DataFrame(timing),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "answers", "page", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    write(observed(a.root, a.answers, a.page), a.out)
