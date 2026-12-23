"""Replay authorized real pilot answers through the identity/structure split."""

import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from strata import locked, require, pd, VIDEOS
from strata_corrections import POSITIVES
from strata_timing import validate_corrections
from strata_time_analysis import read_trial, held_reference
from paths_structure import components, supported, skipped
from paths_opt import prices


def replay_answers(trial, version, labels, ends):
    edges = {(r.seq, r.old, r.new): r.audit for r in labels.itertuples()}
    index = supported(ends)
    c = Counter()
    for s, v in trial.groupby("seq"):
        pos = set()
        neg = set()
        for r in v.itertuples():
            if r.answer in ("uncertain", "invalid"):
                c["unresolved"] += 1
                continue
            targets = [r.new, r.winner] if r.role == "C" else [r.new]
            if r.swap:
                targets.reverse()
            for letter, j in zip("AB", targets):
                if letter in POSITIVES[r.answer]:
                    pos.add((r.old, j))
                elif r.answer == "none" or version == "v2":
                    # Never convert a forced v1 choice into an explicit negative.
                    neg.add((r.old, j))
        spans = {k: val[:2] for (vid, k), val in ends.items() if vid == s}
        arcs = {(i, j) for vid, i, j in edges if vid == s}
        c["positive"] += len(pos)
        c["negative"] += len(neg)
        for block, direct, status in components(pos, neg, spans, arcs):
            c["components"] += 1
            c[status] += 1
            c["multi"] += int(len(block) >= 3)
            c["closure"] += len(list(combinations(block, 2)))
            c["planned"] += len(block) - 1
            c["direct"] += len(direct)
            c["removed_shortcut"] += sum(
                (i, j) in pos
                for i, j in combinations(block, 2)
                if block.index(j) > block.index(i) + 1
            )
            all_ok = status == "complete"
            for i, j in direct:
                c["inferred_bridge"] += int((i, j) not in pos)
                c[edges[s, i, j]] += 1
                skip = skipped(s, i, j, ends, index)
                c["skip"] += int(skip)
                all_ok &= edges[s, i, j] == "correct" and not skip
            c["all_edges_supported"] += int(all_ok)
            c["multi_supported"] += int(all_ok and len(block) >= 3)
    return dict(
        version=version,
        n=len(trial),
        **{
            k: c[k]
            for k in (
                "positive",
                "negative",
                "unresolved",
                "components",
                "closure",
                "multi",
                "complete",
                "overlap",
                "missing",
                "contradiction",
                "planned",
                "direct",
                "removed_shortcut",
                "inferred_bridge",
                "correct",
                "wrong",
                "returns",
                "unknown",
                "skip",
                "all_edges_supported",
                "multi_supported",
            )
        }
    )


def run(folder, tracks, archive, answers, corrections):
    t = locked(folder)
    old = read_trial(answers, t["pilot"])
    new = validate_corrections(
        json.loads(corrections.read_text(encoding="utf-8-sig")), t["pilot"]
    )
    require(len(new) == 12, "Need full supplement")
    for arm in ("mixed", "full", "staged"):
        sample = old if arm == "mixed" else old[old.arm == arm]
        measured = (
            (sample.groupby("role").active.mean() * 12).round().astype(int).to_dict()
        )
        require(measured == prices(arm), "Published price mismatch")
    ends = {}
    labels = held_reference(t["roster"], tracks, archive, VIDEOS, endpoints=ends)
    rows = []
    for scope in ("C", "all"):
        prior = old if scope == "all" else old[old.role == "C"]
        # Keep the original export untouched. Only the C answers are replaced in memory.
        after = prior[t["pilot"].columns.tolist() + ["answer"]].copy()
        after["answer"] = after.item.map(new.set_index("item").answer).fillna(
            after.answer
        )
        for version, trial in [("v1", prior), ("v2", after)]:
            rows.append(
                dict(scope=scope, **replay_answers(trial, version, labels, ends))
            )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("locked", "tracks", "toolkit-zip", "answers", "corrections", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    result = run(a.locked, a.tracks, a.toolkit_zip, a.answers, a.corrections)
    result.to_csv(a.out, index=False, mode="x", lineterminator="\n")
    print(result.to_string(index=False))
