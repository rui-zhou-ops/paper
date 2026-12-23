"""Post-score attrition and contrasts. No refitting, relaxed gates or substituted labels."""

from argparse import ArgumentParser
from pathlib import Path
from functools import lru_cache
from reliability_freeze import frozen, require, np, pd, PAIR
from reliability_source import Checked
from reliability_box import boxes
from reliability_reference import extend, supplemental
from unify_eval import (
    assess,
    reference,
    match_frame,
    load_tracks,
    tracks,
    overlap,
    write,
)


def endpoint_reasons(base, t, links):
    rows = []
    with Checked(base) as z:
        for r in t["roster"].itertuples():
            s = r.seq
            root = base / "front" / s
            by, _ = tracks(root)
            raw = load_tracks(root / "sort.txt")
            gt = reference(z, r)
            owners = {
                (f, k): g
                for f in raw.keys() & gt.keys()
                for g, k in match_frame(gt[f], raw[f], iou_threshold=0.50).items()
            }

            @lru_cache(None)
            def reason(k, head):
                _, b, _, conflict = extend(by, owners, k, head)
                if b is not None:
                    return "supported"
                if conflict:
                    return "mixed_ids"
                times = sorted(by[k], reverse=not head)[:15]
                if len(times) < 5:
                    return "short"
                hits = sum(
                    overlap(by[k][f], boxes(gt, f)).max(initial=0) >= 0.50
                    for f in times
                )
                if hits >= 5:
                    return "assignment"
                return "few_matches" if hits else "no_match"

            for d in links[links.seq.eq(s)].itertuples():
                for side, k, head in [("tail", d.j, False), ("head", d.i, True)]:
                    rows.append(dict(seq=s, side=side, k=k, reason=reason(k, head)))
            reason.cache_clear()
    df = pd.DataFrame(rows)
    out = []
    for unit, q in [
        ("incidences", df),
        ("distinct", df.drop_duplicates(["seq", "side", "k"])),
    ]:
        for side, v in q.groupby("side"):
            for name, g in v.groupby("reason"):
                out.append(
                    dict(unit=unit, side=side, reason=name, n=len(g), total=len(v))
                )
    return pd.DataFrame(out)


def evaluate(base):
    t = frozen(base)
    ref, _, _, dup, _ = assess(base, t, base, open_checked=Checked)
    extra = supplemental(base, t, ref, dup)
    e = extra[extra.role.eq("link")]
    d = ref.merge(
        e.rename(columns=dict(i="new", j="old"))[["seq", "new", "old", "extra"]],
        on=["seq", "new", "old"],
        how="left",
        validate="one_to_one",
    )
    require(
        d.extra.isna().eq(d.audit.eq("returns")).all(), "Missing auxiliary evidence"
    )
    v = t["automatic"].merge(d, on=PAIR, validate="many_to_one")
    rows = []
    for m, g in v.groupby("method"):
        unknown = g.audit.eq("unknown")
        same = g.audit.eq("correct").sum()
        added = (unknown & g.extra.eq("correct")).sum()
        rows.append(
            dict(
                method=m,
                auto=len(g),
                strict_same=same,
                unknown=unknown.sum(),
                additional_same=added,
                additional_different=(unknown & g.extra.eq("wrong")).sum(),
                still_unknown=(unknown & g.extra.eq("unknown")).sum(),
                required_same_for_pooled_10=max(0, (9 * len(g) + 9) // 10 - same),
            )
        )
    # Simple descriptive sensitivity using whole videos as units.
    attr = t["attributes"].merge(ref, on=PAIR, validate="one_to_one")
    require(len(attr) == len(t["attributes"]), "Missing scores")
    results = []
    y = attr.audit.eq("correct")
    for a, b in [
        ("separate", "unify"),
        ("calibrated", "unify"),
        ("calibrated", "separate"),
        ("calibrated", "platt"),
    ]:
        delta = (attr[a + "_p"] - y) ** 2 - (attr[b + "_p"] - y) ** 2
        videos = delta.groupby(attr.seq).agg(["sum", "count", "mean"])
        loo = (delta.sum() - videos["sum"]) / (len(attr) - videos["count"])
        results.append(
            dict(
                method=a,
                control=b,
                n=len(videos),
                better=(videos["mean"] < 0).sum(),
                pooled=delta.mean(),
                equal_video=videos["mean"].mean(),
                leave_one_min=loo.min(),
                leave_one_max=loo.max(),
            )
        )
    pending = e[(e.original == "unknown") & (e.extra == "unknown")]
    return dict(
        coverage_gap=pd.DataFrame(rows),
        sensitivity=pd.DataFrame(results),
        unresolved=endpoint_reasons(base, t, pending),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(evaluate(a.base), a.out)
