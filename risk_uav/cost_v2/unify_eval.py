"""Locked external assessment on VisDrone. No labels are written into decisions."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile
import io

from unify_front import ROOT, VIDEOS, check
from unify_freeze import frozen, PAIR, digest, EVENT, require, np, pd
from unify_trial import read_trial
from unify_overlap import tracks, overlap, fuse
from attributes_eval import check_automatic, priorities, EXTRA, write, rankings
from separation_eval import (
    group_tracks,
    rows,
    match_frame,
    load_tracks,
    stable_id,
    replay,
)
from paths_structure import skipped, supported


def reference(z, r):
    # Ignore unscored regions, negative IDs and out-of-scope classes.
    data = np.loadtxt(
        io.BytesIO(z.read(f"{ROOT}/annotations/{r.seq}.txt")),
        delimiter=",",
        usecols=range(10),
        ndmin=2,
    )
    gt = defaultdict(dict)
    for t, k, x, y, w, h, score, kind, _, _ in data:
        if score <= 0 or k < 0 or kind not in (4, 5, 6, 9) or w <= 0 or h <= 0:
            continue
        key = int(k)
        require(1 <= t <= r.frames and key not in gt[int(t)], "Invalid reference box")
        gt[int(t)][key] = (
            x * r.width / r.raw_width,
            y * 540 / r.raw_height,
            (x + w) * r.width / r.raw_width,
            (y + h) * 540 / r.raw_height,
        )
    return gt


def exclusive(by, i, j, owners):
    only = sorted(by[i].keys() - by[j].keys())
    known = [owners[t, i] for t in only if (t, i) in owners]
    return known[0] if len(known) >= 3 and len(set(known)) == 1 else None


def coeval(by, ids, gt, *, alternatives=None):
    """Audit a local hypothetical merge on co-observations, never change the graph."""
    merged = fuse(by, ids)
    if alternatives:
        require(not set(merged).intersection(alternatives), "Overwritten baseline")
        merged.update(alternatives)
    raw = defaultdict(list)
    for k in ids:
        for t, b in by[k].items():
            raw[t].append(b)
    for method, path in merged.items():
        require(set(path) == set(raw), "Lost or inserted frame")
        require(
            all(len(v) > 1 or np.array_equal(v[0], path[t][1]) for t, v in raw.items()),
            "Modified single observation",
        )
    for t, obs in raw.items():
        if len(obs) < 2:
            continue
        rows = np.asarray(list(gt.get(t, {}).values()), dtype=float).reshape(-1, 4)
        rows[:, 2:] -= rows[:, :2]
        pred = np.stack(obs)
        scores = overlap(pred[:, None, :], rows[None, :, :])
        mask = scores >= 0.50
        shared = bool((mask.all(axis=0)).any())
        # Local best matching for these boxes only, not the official scene metric.
        from association import match_boxes

        xy = pred.copy()
        xy[:, 2:] += xy[:, :2]
        matches = match_boxes(list(gt.get(t, {}).values()), xy, iou_threshold=0.50)
        for name in ("separate", *merged):
            if name == "separate" or merged[name][t] is None:
                cnt = len(pred)
                hits = len(matches)
                quality = sum(scores[j, i] for i, j in matches)
            else:
                cnt = 1
                value = overlap(merged[name][t][1], rows).max(initial=0)
                hits = int(value >= 0.50)
                quality = hits * value
            yield dict(
                method=name,
                observations=1,
                boxes=cnt,
                matched=hits,
                excess=cnt - hits,
                iou_sum=quality,
                competition=int(len(matches) > 1),
                shared_ref=int(shared and len(matches) == 1),
                no_match=int(len(matches) == 0),
                loss=max(0, len(matches) - hits),
                gain=max(0, hits - len(matches)),
            )


def assess(base, t, archive, *, open_checked=None):
    if open_checked is None:
        check(archive)
        open_checked=ZipFile
    ends = {}
    refs = []
    sources = []
    duplicates = []
    frames = []
    with open_checked(archive) as z:
        for r in t["roster"].itertuples():
            path = base / "front" / r.seq
            for key in ("sort", "byte", "detections"):
                require(
                    digest(path / (key + ".txt")) == getattr(r, key + "_sha256"),
                    "Track hash",
                )
            gt = reference(z, r)
            raw = load_tracks(path / "sort.txt")
            owners = {
                (f, k): g
                for f in raw.keys() & gt.keys()
                for g, k in match_frame(gt[f], raw[f], iou_threshold=0.5).items()
            }
            by, _ = tracks(path)
            fragments = group_tracks(rows(path / "sort.txt"))
            for k, tr in fragments.items():
                ends[r.seq, k] = (
                    int(tr[0, 0]),
                    int(tr[-1, 0]),
                    stable_id(owners, tr[:5], k),
                    stable_id(owners, tr[-5:], k),
                )
            d, counts = replay(fragments, owners, r.frames, 30)
            require(counts.get("events", 0) == r.events, "Changed event population")
            if len(d):
                refs.append(d[d.delay.eq(2)].assign(seq=r.seq)[PAIR + ["audit"]])
            sources.append(
                dict(
                    seq=r.seq,
                    frames=r.frames,
                    gt_frames=len(gt),
                    reference_boxes=sum(map(len, gt.values())),
                    tracked_frames=len(raw),
                    boxes=sum(map(len, raw.values())),
                    matched=len(owners),
                    events=r.events,
                )
            )
            for p in t["overlap"][t["overlap"].seq.eq(r.seq)].itertuples():
                a = exclusive(by, p.a, p.b, owners)
                b = exclusive(by, p.b, p.a, owners)
                label = (
                    "unknown"
                    if a is None or b is None
                    else ("correct" if a == b else "wrong")
                )
                key = dict(seq=r.seq, a=p.a, b=p.b)
                outcome = list(coeval(by, [p.a, p.b], gt))
                info = [x for x in outcome if x["method"] == "separate"]
                require(len(info) == p.shared, "Incorrect shared frame count")
                duplicates.append(
                    dict(
                        **key,
                        audit=label,
                        simultaneous_two=any(x["competition"] for x in info),
                        shared_reference=any(x["shared_ref"] for x in info),
                    )
                )
                frames.extend(dict(**key, **x) for x in outcome)
    return (
        pd.concat(refs, ignore_index=True),
        ends,
        pd.DataFrame(sources),
        pd.DataFrame(duplicates),
        pd.DataFrame(frames),
    )


def geometry(d):
    q = d.groupby("method", sort=False).sum(numeric_only=True).reset_index()
    q["matched_iou"] = q.iou_sum / q.matched.replace(0, np.nan)
    return q


def summarize_overlap(t, duplicates, frames):
    d = t["overlap"].merge(duplicates, on=["seq", "a", "b"], validate="one_to_one")
    require(len(d) == len(duplicates) == len(t["overlap"]), "Unscored pair")
    counts = []
    loc = []
    for group, g in [
        ("all", d),
        ("suspect", d[d.suspect]),
        ("strong", d[d.strong]),
        ("batch", d[d.batch]),
    ]:
        for s, v in [("total", g), *list(g.groupby("seq"))]:
            counts.append(
                dict(
                    group=group,
                    seq=s,
                    pairs=len(v),
                    same=v.audit.eq("correct").sum(),
                    different=v.audit.eq("wrong").sum(),
                    unknown=v.audit.eq("unknown").sum(),
                    two_refs=v.simultaneous_two.sum(),
                    shared_ref=v.shared_reference.sum(),
                    shared_only=(v.shared_reference & ~v.simultaneous_two).sum(),
                )
            )
        if len(g):
            subset = frames.merge(
                g[["seq", "a", "b"]], on=["seq", "a", "b"], validate="many_to_one"
            )
            loc.append(
                geometry(subset.drop(columns=["seq", "a", "b"])).assign(group=group)
            )
    return pd.DataFrame(counts), pd.concat(loc, ignore_index=True)


def evaluate(base, archive):
    t = frozen(base)
    ref, ends, sources, duplicates, frames = assess(base, t, archive)
    a, b, prev = check_automatic(
        t, ref, ends, extra=(*EXTRA, "no_road", "unify"), custom=("no_road", "unify")
    )
    p, _ = priorities(t, ref, ends)
    attr = t["attributes"].merge(ref, on=PAIR, validate="one_to_one")
    ranking = rankings(t, attr)
    idx = supported(ends)
    lead = []
    for col in ("score", "fusion_p", "unify_p"):
        x = attr.merge(t["scores"], on=PAIR, validate="one_to_one")
        v = x.sort_values(
            [*EVENT, col, "old"], ascending=[True, True, True, False, True]
        ).drop_duplicates(EVENT)
        lead.append(
            dict(
                method=col,
                events=t["roster"].events.sum(),
                proposed=len(v),
                available=x[x.audit.eq("correct")].groupby(EVENT).ngroups,
                same=v.audit.eq("correct").sum(),
                wrong=v.audit.eq("wrong").sum(),
                returns=v.audit.eq("returns").sum(),
                unknown=v.audit.eq("unknown").sum(),
                skipped=sum(
                    skipped(r.seq, r.old, r.new, ends, idx)
                    for r in v[v.audit.eq("correct")].itertuples()
                ),
            )
        )
    pairs, moves = summarize_overlap(t, duplicates, frames)
    workload = read_trial(base)["counts"].merge(
        t["coverage"], on="seq", validate="one_to_one"
    )
    workload = workload.merge(
        b[b.method.eq("unify")][["seq", "events", "manual", "auto"]],
        on="seq",
        validate="one_to_one",
    )
    actual = t["review"].groupby("seq").new.nunique()
    workload["empty_manual"] = workload.manual - workload.seq.map(actual).fillna(
        0
    ).astype(int)
    require(workload.empty_manual.ge(0).all(), "Missing events")
    return dict(
        automatic=a,
        by_video=b,
        coverage=sources,
        overlap=pairs,
        geometry=moves,
        priority14=prev,
        priority15=p,
        attributes=ranking,
        ranking=pd.DataFrame(lead),
        workload=workload,
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "archive", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(evaluate(a.base, a.archive), a.out)
