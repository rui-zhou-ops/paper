"""Post-review diagnostics. Keep the prespecified judgments and reference rule intact."""

from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from joint_observed import load_study, inputs, np, pd, require, write
from paths_structure import components, skipped, supported
from separation_eval import load_tracks, match_frame, group_tracks, rows, stable_id


def display(items, v):
    effects = []
    sensitivity = []
    for arm in ["primary", "dense", "pooled"]:
        d = items if arm == "pooled" else items[items.arm == arm]
        pair = d.pivot(index="pair", columns="ui", values=["active", "n"])
        diff = pair.active["fold"] - pair.active["full"]
        require(diff.notna().all(), "Missing paired observation")
        sensitivity.append(
            dict(
                cohort=arm,
                pairs=len(pair),
                same_size=(pair.n["fold"] == pair.n["full"]).sum(),
                extra_percent=100 * diff.sum() / pair.active["full"].sum(),
                leave_one_out_slower=(diff.sum() - diff > 0).sum(),
            )
        )
        for ui, r in d.groupby("ui"):
            g = v[v.item.isin(r.item)]
            opt = g[g.optional]
            exposed = opt[opt.human.isin(["same", "different", "other", "uncertain"])]
            accepted = g[g.human.eq("same")]
            only = set(accepted.item) - set(accepted[~accepted.optional].item)
            effects.append(
                dict(
                    cohort=arm,
                    ui=ui,
                    pages=len(r),
                    mean_position=r.item.mean(),
                    mean_active_s=r.active.mean() / 1000,
                    relations=len(g),
                    eligible=len(opt),
                    initially_folded=len(opt) if ui == "fold" else 0,
                    explicitly_reviewed=len(exposed),
                    reviewed_same=exposed.human.eq("same").sum(),
                    reviewed_different=exposed.human.eq("different").sum(),
                    eligible_ref_same=opt.audit.eq("correct").sum(),
                    eligible_ref_different=opt.audit.eq("wrong").sum(),
                    eligible_ref_unknown=opt.audit.eq("unknown").sum(),
                    eligible_unconfirmed_same=(
                        opt.human.eq("same") & opt.audit.eq("unknown")
                    ).sum(),
                    pages_positive_only_optional=len(only),
                )
            )
    return dict(display=pd.DataFrame(effects), sensitivity=pd.DataFrame(sensitivity))


def frame_iou(a, b):
    left = np.maximum(a[:2], b[:2])
    right = np.minimum(a[:2] + a[2:], b[:2] + b[2:])
    intersection = np.prod(np.maximum(0.0, right - left))
    return intersection / (np.prod(a[2:]) + np.prod(b[2:]) - intersection)


def evidence(path, seq, archive):
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        p = Path(tmp) / (seq + "_gt.txt")
        p.write_bytes(z.read("UAV-benchmark-MOTD_v1.0/GT/" + p.name))
        gt = load_tracks(p)
    tracks = load_tracks(path)
    owners = {
        (t, k): identity
        for t in gt.keys() & tracks.keys()
        for identity, k in match_frame(gt[t], tracks[t], iou_threshold=0.5).items()
    }
    fragments = group_tracks(rows(path))
    ends = {
        (seq, k): (
            int(f[0, 0]),
            int(f[-1, 0]),
            stable_id(owners, f[:5], k),
            stable_id(owners, f[-5:], k),
        )
        for k, f in fragments.items()
    }
    return fragments, ends, owners, gt, tracks


def inspect(base, archive, v):
    tables = inputs(base)
    coverage = Counter()
    structure = Counter()
    windows = Counter()
    visited = set()
    for (arm, s), d in v.groupby(["arm", "seq"]):
        root = base if arm == "primary" else base / arm
        path = root / "front" / s / "sort.txt"
        fragments, ends, owners, gt, tracks = evidence(path, s, archive)
        index = supported(ends)
        boxes = {}
        for t, k, x, y, w, h, *_ in np.loadtxt(path, delimiter=","):
            boxes.setdefault(int(k), {})[int(t)] = np.array([x, y, w, h])
        spans = {k: val for (seq, k), val in ends.items() if seq == s}
        attributes = tables[arm]["attributes"]
        edges = set(
            map(tuple, attributes.loc[attributes.seq.eq(s), ["old", "new"]].to_numpy())
        )
        audit = d.merge(
            attributes[["seq", "start", "new", "old", "road_conflict", "foldable"]],
            on=["seq", "start", "new", "old"],
            validate="one_to_one",
        )
        require(
            len(audit) == len(d) and audit.optional.eq(audit.foldable).all(),
            "Changed optional set",
        )
        structure["road_optional"] += int((audit.optional & audit.road_conflict).sum())
        structure["road_fold_arm"] += int(
            (audit.optional & audit.road_conflict & audit.ui.eq("fold")).sum()
        )

        for r in d.itertuples():
            if r.audit == "correct" and r.human == "same":
                structure["confirmed_same"] += 1
                structure["known_skip"] += int(skipped(s, r.old, r.new, ends, index))
            if r.audit != "unknown":
                continue
            old = fragments[r.old][-5:]
            new = fragments[r.new][:5]
            require(old[-1, 0] < r.start and new[0, 0] == r.start, "Unexpected return")
            a, b = spans[r.old][3] is None, spans[r.new][2] is None
            require(a or b, "Unexpected missing reference")
            ids = [
                [owners[int(t), k] for t in f[:, 0] if (int(t), k) in owners]
                for f, k in [(old, r.old), (new, r.new)]
            ]
            side = "both" if a and b else "old" if a else "new"
            coverage[r.human, side] += 1
            coverage[r.human, "mixed"] += int(any(len(set(h)) > 1 for h in ids))
            coverage[r.human, "under_three"] += int(any(len(h) < 3 for h in ids))
            # Count coverage of distinct unstable endpoint windows. A competing
            # box is only a diagnostic for missing evidence. Never assign an ID.
            for side, k, obs, missing in [
                ("old", r.old, old, a),
                ("new", r.new, new, b),
            ]:
                key = (arm, s, side, k)
                if not missing or key in visited:
                    continue
                visited.add(key)
                windows[side, "windows"] += 1
                for t in map(int, obs[:, 0]):
                    windows[side, "frames"] += 1
                    if (t, k) in owners:
                        reason = "matched"
                    elif match_frame(
                        gt.get(t, {}), {k: tracks[t][k]}, iou_threshold=0.5
                    ):
                        reason = "competition"
                    else:
                        reason = "no_eligible"
                    windows[side, reason] += 1

        for _, g in d.groupby("item"):
            yes = g[g.human.eq("same")]
            no = g[g.human.eq("different")]
            if yes.empty:
                continue
            structure["pages_positive"] += 1
            structure["pages_multi"] += int(len(yes) > 1)
            blocks = list(
                components(
                    list(zip(yes.old, yes.new)), list(zip(no.old, no.new)), spans, edges
                )
            )
            require(len(blocks) == 1, "Page must refer to one target")
            state = blocks[0][2]
            structure[state] += 1
            structure["multi_complete"] += int(len(yes) > 1 and state == "complete")
            for i, j in combinations(yes.old, 2):
                structure["prior_pairs"] += 1
                if spans[i][1] < spans[j][0] or spans[j][1] < spans[i][0]:
                    continue
                structure["overlap_pairs"] += 1
                common = boxes[i].keys() & boxes[j].keys()
                if not common:
                    continue
                structure["coexisting_pairs"] += 1
                iou = [frame_iou(boxes[i][t], boxes[j][t]) for t in common]
                structure["pair_frames"] += len(common)
                structure["iou_ge_half"] += sum(int(q >= 0.5) for q in iou)
    counts = [
        "pages_positive",
        "pages_multi",
        "complete",
        "multi_complete",
        "overlap",
        "missing",
        "contradiction",
        "prior_pairs",
        "overlap_pairs",
        "coexisting_pairs",
        "pair_frames",
        "iou_ge_half",
        "confirmed_same",
        "known_skip",
        "road_optional",
        "road_fold_arm",
    ]
    return dict(
        windows=pd.DataFrame(
            [
                dict(
                    side=side,
                    **{
                        k: windows[side, k]
                        for k in [
                            "windows",
                            "frames",
                            "matched",
                            "competition",
                            "no_eligible",
                        ]
                    }
                )
                for side in ["old", "new"]
            ]
        ),
        structure=pd.DataFrame([{k: structure[k] for k in counts}]),
        support=pd.DataFrame(
            [
                dict(
                    human=h,
                    unavailable_old_only=coverage[h, "old"],
                    unavailable_new_only=coverage[h, "new"],
                    unavailable_both=coverage[h, "both"],
                    mixed_ids=coverage[h, "mixed"],
                    under_three=coverage[h, "under_three"],
                )
                for h in sorted(v.loc[v.audit.eq("unknown"), "human"].unique())
            ]
        ),
    )


def summarize(base, page, answers, archive):
    items, v = load_study(base, page, answers, archive)
    return {**display(items, v), **inspect(base, archive, v)}


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "page", "answers", "toolkit-zip", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base, a.page, a.answers, a.toolkit_zip), a.out)
