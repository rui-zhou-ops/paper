"""Node 16 locked evaluation. A missing reference is never a non-vehicle label."""

from argparse import ArgumentParser
from pathlib import Path

from attributes_freeze import (
    PUBLIC,
    PAIR,
    EVENT,
    EXTRA,
    MAIN,
    VOLUME,
    FITS,
    VIDEOS,
    mask,
    locked,
    pd,
    np,
    require,
    RES,
)
from attributes_model import endpoints
from paths_eval import automatic, priorities, write, held_reference
from strata_eval import evaluate as old_evaluate


def cost_seconds():
    d = pd.read_csv(RES / "paths/observed/timing.csv").set_index("arm").loc["split"]
    require(d.pages == 24 and d.active_s == 135.55, "Changed reference price")
    return d.active_s / d.pages


def check_automatic(t, labels, ends, *, extra=EXTRA, volume=VOLUME, custom=()):
    total, by = automatic(t, labels, ends, extra)
    auto = t["automatic"]
    attr = t["attributes"]
    legacy = old_evaluate(t, labels)
    for key in ["auto", "correct", "unknown", "returns", "wrong"]:
        ref = legacy["automatic"].set_index("method")[key]
        require(
            ref.equals(total.set_index("method").loc[ref.index, key]),
            "Legacy difference",
        )
    by = by.rename(columns={"mean_loss": "node15_diagnostic"})
    total = total.rename(columns={"mean_loss": "node15_diagnostic"})
    by["predicted_sum"] = 0.0
    for m in extra:
        x = auto[auto.method == m].merge(attr, on=PAIR, validate="one_to_one")
        require(
            mask(x, m).all() and len(x) == (auto.method == m).sum(), "Blocked selection"
        )
        fit = m.removeprefix("vol_").removeprefix("equal_")
        loss = x[(fit if fit in FITS or fit in custom else "fusion") + "_g"]
        if m not in volume:
            require(
                loss.le(0.20000001).all()
                and loss.groupby(x.seq).mean().le(0.10000001).all(),
                "Risk violation",
            )
        use = by.method == m
        by.loc[use, "predicted_sum"] = (
            by.loc[use, "seq"].map(loss.groupby(x.seq).sum()).fillna(0)
        )
    total["predicted_sum"] = total.method.map(by.groupby("method").predicted_sum.sum())
    for q in (total, by):
        q["mean_bound_input"] = q.pop("predicted_sum").where(
            q.method.isin(extra)
        ) / q.auto.replace(0, np.nan)
        q["manual_equivalent_s"] = q.manual * cost_seconds()
        q["saved_equivalent_s"] = q.saved_vs_fixed2 * cost_seconds()
        q["diagnostic_only"] = q.method.str.startswith("vol_")
    return total, by, legacy["priority"]


def screening(v, events):
    valid = v.old_weak | v.new_weak
    conflict = v.conflict
    tests = dict(
        original=np.zeros(len(v), bool),
        old_weak=v.old_weak,
        new_weak=v.new_weak,
        weak=valid,
        conflict=conflict,
        overlap=valid & conflict,
        combined=valid | conflict,
        **{
            b: v[b + "_diff"].eq(1)
            for b in ("type", "colour", "pattern", "shape", "motion")
        }
    )
    rows = []
    for gate, block in tests.items():
        good = v[~block]
        bad = v[block]
        true = v[v.audit == "correct"].new.nunique()
        lost = true - good[good.audit == "correct"].new.nunique()
        empty = v.new.nunique() - good.new.nunique()
        rows.append(
            dict(
                gate=gate,
                events=events,
                proposed=v.new.nunique(),
                missing=events - v.new.nunique(),
                edges=len(v),
                held=len(bad),
                retained=len(good),
                touched=bad.new.nunique(),
                newly_empty=empty,
                has_same=true,
                lost_events=lost,
                held_same=bad.audit.eq("correct").sum(),
                held_wrong=bad.audit.eq("wrong").sum(),
                held_returns=bad.audit.eq("returns").sum(),
                held_unknown=bad.audit.eq("unknown").sum(),
                available_same=v.audit.eq("correct").sum(),
                available_wrong=v.audit.eq("wrong").sum(),
                available_unknown=v.audit.eq("unknown").sum(),
                available_returns=v.audit.eq("returns").sum(),
            )
        )
    return rows


def rankings(t, attr):
    # At most one predecessor per event, before path packing. A held event
    # receives no positive credit. Evaluate every model on exactly the same events.
    base = t["pool"][PAIR].merge(attr, on=PAIR, validate="one_to_one")
    require(len(base) == attr.groupby(EVENT).ngroups, "Lost reference event")
    rows = []
    for m in ("original", *FITS, "valid_only", "conflict_only", MAIN):
        if m == "original":
            first = base
        else:
            p = m + "_p" if m in FITS else "fusion_p"
            first = (
                attr[mask(attr, m)]
                .sort_values(
                    [*EVENT, p, "old"], ascending=[True, True, True, False, True]
                )
                .drop_duplicates(EVENT)
            )
        joined = base[EVENT + ["audit"]].merge(
            first[EVENT + ["audit"]],
            on=EVENT,
            how="left",
            validate="one_to_one",
            suffixes=("_before", "_after"),
        )
        a, b = joined.audit_before, joined.audit_after
        rows.append(
            dict(
                method=m,
                n=len(b),
                same=b.eq("correct").sum(),
                wrong=b.eq("wrong").sum(),
                unknown=b.eq("unknown").sum(),
                returns=b.eq("returns").sum(),
                held=b.isna().sum(),
                gained=(a.ne("correct") & b.eq("correct")).sum(),
                lost=(a.eq("correct") & b.ne("correct")).sum(),
            )
        )
    return pd.DataFrame(rows)


def orientation(t, ends):
    d = t["endpoints"].copy()
    d["stable"] = [
        ends[r.seq, r.track][2 if r.side == "head" else 3] is not None
        for r in d.itertuples()
    ]
    d["sampled"] = pd.MultiIndex.from_frame(d[["seq", "track"]]).isin(
        pd.MultiIndex.from_frame(t["pilot"][["seq", "track"]])
    )
    return (
        d.groupby(["seq", "weak"])
        .agg(
            n=("track", "size"),
            reference_supported=("stable", "sum"),
            sampled=("sampled", "sum"),
        )
        .reset_index()
    )


def old_cases(root, flags):
    if flags is None:
        return None
    d = pd.read_csv(flags)
    require(len(d) == 2 and set(d.seq) == {"M0704"}, "Not the prior check")
    ends = endpoints(root / "node16/views", root / "node15/front", ["M0704"])
    cases = [ends[r.seq, r.old, "tail"] for r in d.itertuples()]
    return pd.DataFrame(
        [
            dict(
                suspected=len(cases),
                flagged=sum(int(e.weak) for e in cases),
                no_vote=sum(int(e.support == 0) for e in cases),
            )
        ]
    )


def run(root, folder, archive, flags=None):
    t = locked(folder)
    ends = {}
    labels = held_reference(
        t["roster"], root / "node16/front", archive, VIDEOS, endpoints=ends
    )
    total, by, old = check_automatic(t, labels, ends)
    queue, _ = priorities(t, labels, ends)
    attr = t["attributes"].merge(labels, on=PAIR, validate="one_to_one")
    require(len(attr) == len(labels) == len(t["attributes"]), "Incorrect label set")
    records = []
    for r in t["roster"].itertuples():
        records.extend(
            dict(seq=r.seq, **x) for x in screening(attr[attr.seq == r.seq], r.events)
        )
    scores = pd.DataFrame(records)
    agg = scores.groupby("gate", sort=False).sum(numeric_only=True).reset_index()
    results = dict(
        automatic=total,
        auto_by_video=by,
        screen=agg,
        screen_by_video=scores,
        ranking=rankings(t, attr),
        validity=orientation(t, ends),
        legacy14_priority=old,
        legacy15_priority=queue,
    )
    if flags is not None:
        results["prior_cases"] = old_cases(root, flags)
    return results


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for key in ("root", "locked", "toolkit-zip", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--flags", type=Path)
    a = p.parse_args()
    write(run(a.root, a.locked, a.toolkit_zip, a.flags), a.out)
