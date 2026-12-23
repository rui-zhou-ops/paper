"""Post-score diagnostics of missing support and review opportunities, no refitting."""

import argparse
from pathlib import Path
from zipfile import ZipFile

from attributes_model import endpoints
from attributes_eval import (
    locked,
    held_reference,
    VIDEOS,
    cost_seconds,
    PAIR,
    write,
    pd,
    np,
    require,
    mask,
    EVENT,
)


def comparison(t, attr):
    """Count residual manual tasks at each policy's own frozen volume."""
    out = []
    decisions = t["automatic"]
    for key in (
        "fixed2",
        "score",
        "node12",
        "split",
        "protected",
        "path",
        "base16",
        "fusion",
        "conflict_only",
        "combined",
    ):
        auto = decisions.loc[decisions.method.eq(key), PAIR]
        require(not auto.duplicated(EVENT).any(), "Duplicate decision")
        if key == "fusion":
            fusion = set(map(tuple, auto.to_numpy()))
        if key == "conflict_only":
            require(
                set(map(tuple, auto.to_numpy())) == fusion,
                "Incomparable automated edges",
            )
        manual = int(t["roster"].events.sum()) - len(auto)
        rest = attr[~attr.set_index(EVENT).index.isin(auto.set_index(EVENT).index)]
        kept = rest[mask(rest, key)]
        before = rest[rest.audit.eq("correct")].groupby(EVENT).ngroups
        after = kept[kept.audit.eq("correct")].groupby(EVENT).ngroups
        sizes = kept.groupby(EVENT).size()
        out.append(
            dict(
                method=key,
                manual=manual,
                pairs=len(kept),
                extra_pairs=len(kept) - len(sizes),
                empty_events=manual - len(sizes),
                multi=(sizes > 1).sum(),
                lost_events=before - after,
            )
        )
    v = pd.DataFrame(out).set_index("method")
    for col in ["manual", "extra_pairs", "empty_events"]:
        v["delta_" + col] = v[col] - v.loc["fixed2", col]
    v["delta_base_s"] = v.delta_manual * cost_seconds()
    return v.reset_index()


def run(root, archive):
    t = locked(root / "locked")
    ends = {}
    labels = held_reference(
        t["roster"], root / "front", archive, VIDEOS, endpoints=ends
    )
    attr = t["attributes"].merge(labels, on=PAIR, validate="one_to_one")
    ep = endpoints(root / "views", root / "front", VIDEOS)
    coverage = []
    with ZipFile(archive) as z:
        for s, n in VIDEOS.items():
            with z.open("UAV-benchmark-MOTD_v1.0/GT/" + s + "_gt.txt") as handle:
                table = pd.read_csv(handle, header=None)
            v = attr[attr.seq == s]
            x = [(ends[s, r.old][3], ends[s, r.new][2]) for r in v.itertuples()]
            coverage.append(
                dict(
                    seq=s,
                    frames=n,
                    gt_frames=table[0].nunique(),
                    gt_boxes=len(table),
                    gt_tracks=table[1].nunique(),
                    edges=len(v),
                    both_missing=sum(a is None and b is None for a, b in x),
                    only_old_missing=sum(a is None and b is not None for a, b in x),
                    only_new_missing=sum(a is not None and b is None for a, b in x),
                    both_clear=sum(a is not None and b is not None for a, b in x),
                )
            )
    records = []
    for r in attr.itertuples():
        a, b = ep[r.seq, r.old, "tail"], ep[r.seq, r.new, "head"]
        require(r.old_weak == a.weak and r.new_weak == b.weak, "Gate drift")
        low = min(a.support, b.support) < 2 / 3
        state = (
            "low_votes" if low else ("static_only" if a.weak or b.weak else "retained")
        )
        records.append(
            dict(
                seq=r.seq,
                state=state,
                ref=r.audit,
                side=min(a.width, b.width, a.height, b.height),
                peak=min(a.peak, b.peak),
                zero=int(min(a.support, b.support) == 0),
            )
        )
    d = pd.DataFrame(records)
    reasons = (
        d.groupby(["ref", "state"])
        .agg(
            edges=("side", "size"),
            zero_vote=("zero", "sum"),
            median_short_side_px=("side", "median"),
            median_weaker_peak=("peak", "median"),
        )
        .reset_index()
    )
    # Each comparison below uses the same manual events after fusion only.
    auto = t["automatic"].query('method=="fusion"')
    remaining = attr[
        ~attr.set_index(["seq", "new"]).index.isin(auto.set_index(["seq", "new"]).index)
    ]
    variants = {
        "all": np.zeros(len(remaining), bool),
        "conflict": remaining.conflict,
        "weak": remaining.old_weak | remaining.new_weak,
        "combined": remaining.old_weak | remaining.new_weak | remaining.conflict,
    }
    workload = []
    for key, block in variants.items():
        v = remaining[~block]
        manual = int(t["roster"].events.sum()) - len(auto)
        n = v.groupby(["seq", "new"]).size()
        lost = (
            remaining[remaining.audit.eq("correct")].groupby(["seq", "new"]).ngroups
            - v[v.audit.eq("correct")].groupby(["seq", "new"]).ngroups
        )
        workload.append(
            dict(
                gate=key,
                fixed_auto=len(auto),
                manual=manual,
                pairs=len(v),
                with_candidates=len(n),
                empty=manual - len(n),
                multi=(n > 1).sum(),
                extra_pairs=len(v) - len(n),
                lost_events=lost,
                one_check_per_event_s=manual * cost_seconds(),
            )
        )
    return dict(
        posthoc_coverage=pd.DataFrame(coverage),
        posthoc_causes=reasons,
        posthoc_workload=pd.DataFrame(workload),
        posthoc_comparison=comparison(t, attr),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "toolkit-zip", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    a = parser.parse_args()
    write(run(a.root, a.toolkit_zip), a.out)
