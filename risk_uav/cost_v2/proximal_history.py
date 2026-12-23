"""Read-only historical reference joins and event-level opportunity accounting."""

from argparse import ArgumentParser
from pathlib import Path
from proximal_freeze import read_locked, require, assess, write, np, pd
from proximal_evidence import OLD, PAIR, tracks, overlap
from reliability_source import Checked as Checked19
from multiframe_source import Checked as Checked20
from effort_source import Checked as Checked21
from unify_eval import EVENT, skipped, supported, reference, load_tracks, match_frame
from reliability_box import boxes

READERS = {19: Checked19, 20: Checked20, 21: Checked21}
KEY = ["seq", "track", "side"]


def view(base, i):
    root = base.parent / f"node{i}"
    data = (
        OLD[i].frozen(root)
        if i in OLD
        else read_locked(root / "locked", root / "locked")
    )
    loc = base / f"evidence{i}"
    return {**data, **read_locked(loc, loc)}


def raw(t):
    x = (
        t["attributes"]
        .merge(t["scores"], on=PAIR, validate="one_to_one")
        .merge(t["points"], on=PAIR, validate="one_to_one")
    )
    require(len(x) == len(t["attributes"]), "Missing scores")
    for name, side in [("new", "head"), ("old", "tail")]:
        a = (
            t["anchors"]
            .query("side==@side")
            .drop(columns="side")
            .add_prefix(name + "_")
        )
        x = x.merge(
            a,
            left_on=["seq", name],
            right_on=[name + "_seq", name + "_track"],
            validate="many_to_one",
        )
    x["multi"] = x.groupby(EVENT).old.transform("size").gt(1)
    x["eligible"] = x.ordered & x.new_count.ge(3) & x.old_count.ge(3)
    return x


def labels(root, t, reader):
    ref, ends, *_ = assess(root, t, root, open_checked=reader)
    idx = supported(ends)
    ref["skipped"] = [
        r.audit == "correct" and skipped(r.seq, r.old, r.new, ends, idx)
        for r in ref.itertuples()
    ]
    ref["direct"] = ref.audit.eq("correct") & ~ref.skipped
    anchors = []
    with reader(root) as z:
        for r in t["roster"].itertuples():
            q = t["anchors"].query("seq==@r.seq")
            if not len(q):
                continue
            path = root / "front" / r.seq
            gt = reference(z, r)
            by = tracks(path)[0]
            stream = load_tracks(path / "sort.txt")
            owner = {
                (f, k): j
                for f in stream.keys() & gt.keys()
                for j, k in match_frame(gt[f], stream[f], iou_threshold=0.5).items()
            }
            for a in q.itertuples():
                k = a.track
                f = (min if a.side == "head" else max)(by[k])
                b = by[k][f]

                def candidates(u):
                    s = overlap(b, boxes(gt, u))
                    return [key for key, hit in zip(gt.get(u, {}), s) if hit >= 0.3]

                same = candidates(f)
                # Diagnostic only: a static window around the observed box, never an identity assignment.
                near = [
                    candidates(f + d) for d in (-2, -1, 1, 2) if 1 <= f + d <= r.frames
                ]
                votes = [v[0] for v in near if len(v) == 1]
                strong = (
                    len(votes) >= 2
                    and len(set(votes)) == 1
                    and all(len(v) <= 1 for v in near)
                )
                j = owner.get((f, k))
                anchors.append(
                    dict(
                        seq=r.seq,
                        track=k,
                        side=a.side,
                        matched=j is not None,
                        weak_only=j is None and bool(same),
                        nearby_ref=strong,
                        nearby_conflict=strong and j is not None and votes[0] != j,
                        crowded_ref=len(same) > 1,
                    )
                )
    return ref, pd.DataFrame(anchors)


def best(x, col):
    return x.sort_values(
        [*EVENT, col, "old"], ascending=[True, True, True, False, True]
    ).drop_duplicates(EVENT)


def funnel(t, x, i):
    data = []
    fixed = t["automatic"].query("method=='score'")[PAIR]
    for s, events in [
        ("total", t["roster"].events.sum()),
        *zip(t["roster"].seq, t["roster"].events),
    ]:
        d = x if s == "total" else x[x.seq.eq(s)]
        lead = best(d, "score")
        chosen = d.merge(fixed, on=PAIR, validate="one_to_one")
        direct = d[d.direct]
        top = lead[lead.direct]
        # Diagnostic greedy one-in/one-out on original direct leaders, no oracle selection in deployment.
        competing = (
            lead[lead.eligible]
            .sort_values(["score", "start", "new"], ascending=[False, True, True])
            .drop_duplicates(["seq", "old"])
        )
        free = competing[competing.direct]

        def keys(q):
            return set(q.set_index(PAIR).index)

        count = direct.groupby(EVENT).ngroups
        got = keys(chosen[chosen.direct])
        budget = keys(free)
        data.append(
            dict(
                node=i,
                seq=s,
                events=events,
                proposed=len(lead),
                available=d[d.audit.eq("correct")].groupby(EVENT).ngroups,
                direct_available=count,
                top_same=lead.audit.eq("correct").sum(),
                top_skip=lead.skipped.sum(),
                top_direct=len(top),
                lost_rank=count - len(top),
                lost_slot=len(top) - len(free),
                slot_direct=len(free),
                also_score=len(budget & got),
                outside_score=len(budget - got),
                other_direct=len(got - budget),
                selected=len(chosen),
                selected_same=chosen.audit.eq("correct").sum(),
                selected_direct=len(got),
                single=lead.new_count.eq(1).sum(),
                multi=lead.multi.sum(),
                multi_recoverable=direct[direct.multi].groupby(EVENT).ngroups,
            )
        )
    return pd.DataFrame(data)


def historical(base, out):
    out.mkdir(exist_ok=False)
    cuts = []
    for i, reader in READERS.items():
        t = view(base, i)
        y, a = labels(base.parent / f"node{i}", t, reader)
        y.to_csv(out / f"y{i}.csv", index=False, mode="x")
        a.to_csv(out / f"a{i}.csv", index=False, mode="x")
        x = raw(t).merge(y, on=PAIR, validate="one_to_one")
        require(len(x) == len(t["attributes"]), "Incomplete replay")
        f = funnel(t, x, i)
        print(f.iloc[0].to_dict(), flush=True)
        cuts.append(f)
    pd.concat(cuts, ignore_index=True).to_csv(
        out / "funnel.csv", index=False, mode="x", lineterminator="\n"
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    historical(args.base, args.out)
