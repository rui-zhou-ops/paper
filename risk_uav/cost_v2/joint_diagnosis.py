"""Post-score checks. No reranking, no changes to the candidate sets."""

from pathlib import Path
from argparse import ArgumentParser
from joint_model import odds, posterior
from separation_eval import (
    ZipFile,
    TemporaryDirectory,
    load_tracks,
    match_frame,
    rows,
    group_tracks,
    replay,
)
from joint_eval import (
    locked,
    held_reference,
    write,
    pd,
    np,
    require,
    PAIR,
    EVENT,
    VIDEOS,
    ARMS,
)


def source(r, tracks, archive):
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        path = Path(tmp) / (r.seq + "_gt.txt")
        path.write_bytes(z.read("UAV-benchmark-MOTD_v1.0/GT/" + path.name))
        gt = load_tracks(path)
        gtrows = pd.read_csv(path, header=None)
    path = tracks / r.seq / "sort.txt"
    pred = load_tracks(path)
    fragments = group_tracks(rows(path))
    owners = {
        (t, k): g
        for t in pred.keys() & gt.keys()
        for g, k in match_frame(gt[t], pred[t], iou_threshold=0.5).items()
    }
    x, totals = replay(fragments, owners, r.frames, 30)
    require(totals["events"] == r.events, "Coverage changed")
    return dict(
        seq=r.seq,
        frames=r.frames,
        gt_frames=len(gt),
        gt_boxes=len(gtrows),
        gt_ids=gtrows[1].nunique(),
        tracked_frames=len(pred),
        track_boxes=sum(map(len, fragments.values())),
        matched_boxes=len(owners),
        fragments=len(fragments),
        at_least_five=sum(len(v) >= 5 for v in fragments.values()),
        possible_before_gate=totals["eligible_gt"],
        possible_after_gate=totals["gated_gt"],
        possible_after_wait=x[(x.delay == 2) & (x.audit == "correct")].new.nunique(),
        events=r.events,
    )


def display_effect(x):
    """Hold routing and both protected first choices fixed. No human inference."""
    extra = x.manual & ~x.original & ~x["first"]
    effects = []
    for mode in ["joint", "no_road", "no_aux", "low"]:
        if mode == "low":
            mask = x.low
        else:
            p = posterior(x.id_before, odds(x, mode))
            conflict = (
                x.conflict
                | (x.road_conflict & (mode != "no_road"))
                | (x.aux.lt(0) & (mode != "no_aux"))
            )
            mask = extra & conflict & p.le(0.20)
        if mode == "joint":
            require(mask.equals(x.foldable), "Inconsistent reconstruction of display")
        for s, d in [("total", x), *list(x.groupby("seq"))]:
            folded = d[mask.loc[d.index]]
            extra_joint = d[d.foldable & ~mask.loc[d.index]]
            effects.append(
                dict(
                    seq=s,
                    mode=mode,
                    hidden=len(folded),
                    common=folded.foldable.sum(),
                    same=folded.audit.eq("correct").sum(),
                    different=folded.audit.eq("wrong").sum(),
                    unresolved=folded.audit.isin(["unknown", "returns"]).sum(),
                    joint_only=len(extra_joint),
                    joint_only_same=extra_joint.audit.eq("correct").sum(),
                    joint_only_different=extra_joint.audit.eq("wrong").sum(),
                    joint_only_unresolved=extra_joint.audit.isin(
                        ["unknown", "returns"]
                    ).sum(),
                )
            )
    return pd.DataFrame(effects)


def run(base, arm, archive):
    folder = base if arm == "primary" else base / arm
    t = locked(folder / "locked", arm)
    ref = held_reference(t["roster"], folder / "front", archive, VIDEOS)
    x = t["attributes"].merge(ref, on=PAIR, validate="one_to_one")
    auto = t["automatic"]
    quality = []
    overlap = []
    for s, d in [("total", x), *list(x.groupby("seq"))]:
        v = auto[auto.seq.isin(d.seq)]
        sets = {m: set(map(tuple, g[PAIR].to_numpy())) for m, g in v.groupby("method")}
        key = sets.get("joint", set())

        def first(col):
            return set(
                map(
                    tuple,
                    d.sort_values(
                        [*EVENT, col, "old"], ascending=[True, True, True, False, True]
                    )
                    .drop_duplicates(EVENT)[PAIR]
                    .to_numpy(),
                )
            )

        for m in ("no_road", "fusion", "no_aux", "path", "score"):
            chosen = sets.get(m, set())
            col = {"score": "score", "path": None}.get(m, m + "_p")
            overlap.append(
                dict(
                    seq=s,
                    method=m,
                    joint=len(key),
                    other=len(chosen),
                    common=len(key & chosen),
                    changed_first=len(first("joint_p") - first(col)) if col else np.nan,
                )
            )
        for group, g in [
            ("all", d),
            ("road", d[d.road_conflict | d.parking.gt(0)]),
            ("known", d[d.audit.isin(["correct", "wrong"])]),
        ]:
            if not len(g):
                continue
            y = g.audit.eq("correct").astype(float)
            for method in ("joint", "no_road", "no_aux", "fusion"):
                p = g[method + "_p"]
                quality.append(
                    dict(
                        seq=s,
                        group=group,
                        method=method,
                        n=len(g),
                        same=int(y.sum()),
                        changed=(abs(p - g.no_road_p) > 1e-10).sum(),
                        mean_p=p.mean(),
                        brier=((p - y) ** 2).mean(),
                    )
                )
    return dict(
        posthoc_source=pd.DataFrame(
            [source(r, folder / "front", archive) for r in t["roster"].itertuples()]
        ),
        posthoc_overlap=pd.DataFrame(overlap),
        posthoc_brier=pd.DataFrame(quality),
        posthoc_display=display_effect(x),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "toolkit-zip", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    for arm in ARMS:
        write(run(a.base, arm, a.toolkit_zip), a.out / arm)
