"""Independent scores only after predictions and the review allocation are public commitments."""

from argparse import ArgumentParser
from pathlib import Path
from expanded_freeze import locked
from expanded_source import Checked
from expanded_trial import select, trial
from proximal_history import labels, require, write, PAIR, EVENT, best, funnel
from proximal_model import predictors, VARIANTS
from proximal_eval import decision
from proximal_freeze import assess, enhance, original, fusion, summaries, layered
from netcost_eval import (
    BASE,
    LABELS,
    diagnostics,
    summarize_events,
    upper_bound,
    pd,
    np,
)
from netcost_scope import opportunities, scope


def snapshots(base):
    return locked(base, "locked")


def queues(base):
    return locked(base, "queue")


def inputs(base):
    t = {**snapshots(base), **locked(base, "evidence")}
    pred = locked(base, "pred")
    v, n = select(t, pred)
    pd.testing.assert_frame_equal(trial(base), v, check_dtype=False)
    return t, pred


def scored(base):
    t, pred = inputs(base)
    ref, _ = labels(base, t, Checked)
    x = predictors(t).merge(ref, on=PAIR, validate="one_to_one")
    x["strict_ok"] = x.audit == "correct"
    x = x.merge(pred["probs"][PAIR + list(VARIANTS)], on=PAIR, validate="one_to_one")
    require(
        len(x) == len(t["attributes"])
        and (x.direct == (x.strict_ok & ~x.skipped)).all(),
        "Reference join",
    )
    return t, pred, x


def legacy(base):
    v = original(base, snapshots=snapshots, queues=queues, open_checked=Checked)
    v.update(fusion(base, snapshots=snapshots, open_checked=Checked))
    t = snapshots(base)
    ref, _, _, dup, _ = assess(base, t, base, open_checked=Checked)
    a, h = enhance(base, t, ref, dup, open_checked=Checked)
    v.update(summaries(a, h))
    v.update(layered(t, queues(base), a))
    require(
        len(v["automatic"]) == 41 and v["allocation"].method.nunique() == 6,
        "Missing controls",
    )
    return v


def evaluation(base):
    t, pred, x = scored(base)
    z = pred["choices"]
    v = pred["calibrated"]
    c = t["automatic"].query("method in @BASE")
    old = pred["previous"].query("method=='joint'")[PAIR].assign(method="joint22")
    choices = pd.concat([c, old], ignore_index=True)
    lead = pd.concat([best(v, "raw")[PAIR], best(x, "score")[PAIR]]).drop_duplicates(
        EVENT
    )
    fees = lead.merge(pred["clock"], on=PAIR, validate="one_to_one")
    c = choices.merge(fees[EVENT + ["gamma"]], on=EVENT, validate="many_to_one")
    require(len(c) == len(choices), "Lost control")
    u = pd.concat(
        [z, c.rename(columns={"gamma": "seconds"}).assign(p=np.nan)], ignore_index=True
    )
    data = u.merge(x[PAIR + LABELS], on=PAIR, validate="many_to_one")
    require(
        len(data) == len(u) and not data.duplicated(["method", *EVENT]).any(),
        "Lost choice",
    )
    out = summarize_events(data, t["roster"][["seq", "events"]].assign(node=25))
    out["summary"] = out["summary"].query("node==25")
    out.update(
        {"previous_" + k: v for k, v in decision(t, x, pred["previous"], 25).items()}
    )
    report = v.merge(x[PAIR + LABELS], on=PAIR, validate="one_to_one").assign(node=25)
    out.update({k: q.query("node==25") for k, q in diagnostics(report).items()})
    out["ceilings"] = upper_bound({25: (t, x)})
    out["scope"] = scope(opportunities(t, x, v, z, 25)).query("node==25")
    out["funnel"] = funnel(t, x, 25)
    return out


if __name__ == "__main__":
    a = ArgumentParser()
    a.add_argument("--base", required=True, type=Path)
    a.add_argument("--out", required=True, type=Path)
    a.add_argument("--legacy", action="store_true")
    v = a.parse_args()
    data = legacy(v.base) if v.legacy else evaluation(v.base)
    write(data, v.out)
