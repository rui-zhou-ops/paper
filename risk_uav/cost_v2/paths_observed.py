"""Real node 15 paired trial. Keep individual responses and elapsed times private."""

import argparse
from pathlib import Path
import json

from paths_trial import design, validate, digest, panels
from paths_freeze import locked
from paths_front import VIDEOS
from paths_eval import write, held_reference
from paths_structure import components
from strata import require, pd, np
from strata_time_analysis import exact_p

DESIGN = "7770d1a5e38c514afc34c5d9ddfd35b9ec28bd0183c17ff32a082a62c0712aaf"
ARMS = ("joint", "split")
ANSWERS = ("same", "different", "unknown", "invalid")


def trial(root, answers, t, labels):
    path = root / "trial/design.csv"
    require(digest(path) == DESIGN, "Unrecognized trial")
    d = pd.read_csv(path)
    pd.testing.assert_frame_equal(d, design(t, labels))
    data = json.loads(answers.read_text(encoding="utf-8-sig"))
    page = (root / "trial/node15-time.html").read_text(encoding="utf8")
    payload = json.JSONDecoder().raw_decode(page.split("const data=", 1)[1])[0]
    items, images = panels(
        dict(pilot=d, roster=t["roster"]), root / "frames", root / "front"
    )
    tag = "paths15-v1-" + DESIGN
    require(
        payload == dict(tag=tag, items=items, images=images), "Displayed panels differ"
    )
    return validate(data, d, tag)


def timings(d, flags):
    sums = d.groupby(["pair", "arm"]).active.sum().unstack()
    require(sums.shape == (12, 2) and sums.notna().all().all(), "Incomplete pairs")
    meta = d.groupby("pair")
    masks = {
        "all": np.ones(len(sums), bool),
        "no_pause": meta.pauses.sum().eq(0),
        "same_video": meta.seq.nunique().eq(1),
    }
    if flags:
        affected = d[d.apply(lambda r: (r.seq, r.old) in flags, axis=1)].pair
        masks["posthoc_no_flagged_pair"] = ~sums.index.isin(affected)
    rows = []
    for name, mask in masks.items():
        z = sums.loc[mask]
        diff = z.joint - z.split
        rows.append(
            dict(
                scope=name,
                pairs=len(z),
                joint_s=z.joint.sum() / 1000,
                split_s=z.split.sum() / 1000,
                total_delta_s=diff.sum() / 1000,
                mean_delta_s=diff.mean() / 1000,
                median_delta_s=diff.median() / 1000,
                relative_delta=diff.sum() / z.split.sum(),
                joint_faster=(diff < 0).sum(),
                ties=(diff == 0).sum(),
                exact_two_sided=exact_p(diff.to_numpy()),
            )
        )
    return pd.DataFrame(rows)


def expand(d, labels):
    ref = {(r.seq, r.old, r.new): r.audit for r in labels.itertuples()}
    rows = []
    for r in d.itertuples():
        require(not r.swap, "Unexpected switch")
        targets = [r.new, r.winner] if r.role == "C" else [r.new]
        for j, a in zip(targets, r.answers, strict=True):
            outcome = ref[r.seq, r.old, j]
            truth = {"correct": "same", "wrong": "different"}.get(outcome, "unclear")
            rows.append(
                dict(
                    pair=r.pair,
                    arm=r.arm,
                    seq=r.seq,
                    old=r.old,
                    new=j,
                    answer=a,
                    truth=truth,
                    agree=truth == a,
                )
            )
    q = pd.DataFrame(rows)
    require(
        len(q) == 48
        and not q.duplicated(["seq", "old", "new"]).any()
        and q.groupby(["pair", "arm"]).size().eq(2).all(),
        "Invalid relation design",
    )
    return q


def quality(q, labels, ends):
    matrix, groups = [], []
    for arm, g in q.groupby("arm"):
        for level in ("all", "same", "different", "unclear"):
            v = g if level == "all" else g[g.truth == level]
            clear = v.truth.ne("unclear")
            known = clear & v.answer.isin(["same", "different"])
            matrix.append(
                dict(
                    arm=arm,
                    reference=level,
                    n=len(v),
                    **{a: v.answer.eq(a).sum() for a in ANSWERS},
                    clear=clear.sum(),
                    resolved=known.sum(),
                    correct=v.agree.sum(),
                    errors=(known & ~v.agree).sum()
                )
            )
        both_ref = both_human = both_recovered = clear_groups = complete = 0
        bridge = missing = overlap = bridge_supported = bridge_wrong = 0
        ref = {(r.seq, r.old, r.new): r.audit for r in labels.itertuples()}
        for _, sub in g.groupby("pair"):
            require(sub.seq.nunique() == sub.old.nunique() == 1, "Mixing vehicles")
            dual = sub.truth.eq("same").all()
            chosen = sub.answer.eq("same").all()
            both_ref += int(dual)
            both_human += int(chosen)
            both_recovered += int(dual and chosen)
            clear_groups += int(sub.truth.ne("unclear").all())
            complete += int(sub.agree.all())
            if chosen:
                s = sub.seq.iloc[0]
                i = sub.old.iloc[0]
                spans = {k: val[:2] for (seq, k), val in ends.items() if s == seq}
                arcs = {(a, b) for seq, a, b in ref if seq == s}
                block, direct, status = next(
                    components({(i, j) for j in sub.new}, set(), spans, arcs)
                )
                if status == "complete":
                    bridge += 1
                    bridge_supported += int(ref[s, block[1], block[2]] == "correct")
                    bridge_wrong += int(ref[s, block[1], block[2]] == "wrong")
                else:
                    missing += int(status == "missing")
                    overlap += int(status == "overlap")
        groups.append(
            dict(
                arm=arm,
                groups=g.pair.nunique(),
                clear_groups=clear_groups,
                both_decisions_correct=complete,
                dual_reference=both_ref,
                dual_answers=both_human,
                dual_recovered=both_recovered,
                bridge=bridge,
                bridge_same=bridge_supported,
                bridge_wrong=bridge_wrong,
                bridge_unclear=bridge - bridge_supported - bridge_wrong,
                missing=missing,
                overlap=overlap,
            )
        )
    return pd.DataFrame(matrix), pd.DataFrame(groups)


def observed(d, labels, ends, flags):
    q = expand(d, labels)
    matrix, groups = quality(q, labels, ends)
    totals = []
    for arm in ARMS:
        v = d[d.arm == arm]
        totals.append(
            dict(
                arm=arm,
                pages=len(v),
                groups=v.pair.nunique(),
                relations=v.answers.map(len).sum(),
                active_s=v.active.sum() / 1000,
                wall_s=v.wall.sum() / 1000,
                edits=v.edits.sum(),
                pauses=v.pauses.sum(),
                paused_pages=v.pauses.gt(0).sum(),
                seconds_per_group=v.active.sum() / 12000,
            )
        )
    out = dict(
        timing=pd.DataFrame(totals),
        paired=timings(d, flags),
        quality=matrix,
        groups=groups,
    )
    if flags:
        sub = d[d.apply(lambda r: (r.seq, r.old) in flags, axis=1)]
        require(len(sub.groupby(["seq", "old"])) == len(flags), "Unknown visual flag")
        out["posthoc_visual"] = pd.DataFrame(
            [
                dict(
                    original_tracks=len(flags),
                    pages=len(sub),
                    relations=sub.answers.map(len).sum(),
                    active_s=sub.active.sum() / 1000,
                    pairs_affected=sub.pair.nunique(),
                )
            ]
        )
    return out


def run(root, archive, answers, flag_file=None):
    t = locked(root / "locked")
    ends = {}
    labels = held_reference(
        t["roster"], root / "front", archive, VIDEOS, endpoints=ends
    )
    d = trial(root, answers, t, labels)
    flags = set()
    if flag_file:
        flagged = pd.read_csv(flag_file)
        flags = set(zip(flagged.seq, flagged.old))
    return observed(d, labels, ends, flags)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "toolkit-zip", "answers", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--flags", type=Path)
    a = p.parse_args()
    write(run(a.root, a.toolkit_zip, a.answers, a.flags), a.out)
