"""Replay voluntary, untimed v2 supplements without revising the timed v1 study."""

import argparse
import json
from pathlib import Path
from collections import Counter

from strata import ROLES, PUBLIC, PAIR, VIDEOS, locked, require, np, pd
from strata_timing import classify, validate_corrections, correction_summary
from strata_time_analysis import (
    read_trial,
    held_reference,
    paired_effects,
    priority_table,
    projections,
)

OUT = PUBLIC / "corrections"
POSITIVES = {
    "A": frozenset("A"),
    "B": frozenset("B"),
    "both": frozenset("AB"),
    "none": frozenset(),
    "uncertain": frozenset(),
    "invalid": frozenset(),
}


def reference_by_display(row):
    # The challenger is shown in position A unless the locked swap bit was set.
    return {
        "A": row.rival if row.swap else row.audit,
        "B": row.audit if row.swap else row.rival,
    }


def compare(original, extra, labels):
    keys = ["item", *PAIR, "role", "pair", "arm", "winner", "swap"]
    match = extra.merge(
        original[keys + ["answer"]].rename(columns={"answer": "prior"}),
        on=keys,
        validate="one_to_one",
    )
    require(
        len(match) == len(extra) and match.role.eq("C").all(), "Original trial mismatch"
    )
    after = classify(match, labels, v2=True)
    before = classify(original.loc[original.item.isin(extra.item)], labels)
    changed = after[after.answer != after.prior]
    expanded = changed.prior.isin(["A", "B"]) & changed.answer.eq("both")
    transitions = pd.DataFrame(
        [
            dict(
                eligible=original.role.eq("C").sum(),
                supplemented=len(match),
                unchanged=len(match) - len(changed),
                changed=len(changed),
                single_to_both=expanded.sum(),
                other_changes=(~expanded).sum(),
                changed_pairs=changed.pair.nunique(),
                changed_existence=sum(
                    bool(POSITIVES[r.prior]) != bool(POSITIVES[r.answer])
                    for r in changed.itertuples()
                ),
            )
        ]
    )
    summary = []
    for name, group in [("original", before), ("supplement", after)]:
        single = group.answer.isin(["A", "B"])
        summary.append(
            dict(
                version=name,
                n=len(group),
                only_one=single.sum(),
                both=group.answer.eq("both").sum(),
                neither=group.answer.eq("none").sum(),
                unresolved=group.unresolved.sum(),
                reference_unclear=group.unknown.sum(),
                clear=group.clear.sum(),
                agreement=(group.clear & ~group.wrong).sum(),
                errors=group.wrong.sum(),
            )
        )
    # Each positive relation is counted once. A missed option is not a negative label.
    relations = {k: Counter() for k in ("original", "supplement", "added", "removed")}
    for r in after.itertuples():
        ref = reference_by_display(r)
        a, b = POSITIVES[r.prior], POSITIVES[r.answer]
        for key, selected in (
            ("original", a),
            ("supplement", b),
            ("added", b - a),
            ("removed", a - b),
        ):
            relations[key].update(ref[pos] for pos in selected)
    evidence = pd.DataFrame(
        [
            dict(
                version=k,
                positive=sum(c.values()),
                supported=c["correct"],
                contradicted=c["wrong"],
                unclear=c["unknown"] + c["returns"],
            )
            for k, c in relations.items()
        ]
    )
    return after, dict(
        transitions=transitions, questions=pd.DataFrame(summary), relations=evidence
    )


def time_relation(a, b):
    require(len(a) > 0 and len(b) > 0, "Empty candidate track")
    if max(a) < min(b) or max(b) < min(a):
        gap = max(min(a), min(b)) - min(max(a), max(b)) - 1
        return "separate", gap
    return ("shared_frame" if set(a) & set(b) else "overlapping_ranges"), None


def intervals(after, tracks):
    counts = Counter()
    selected = after[after.answer.eq("both")]
    for seq, part in selected.groupby("seq"):
        times = pd.read_csv(tracks / seq / "sort.txt", header=None, usecols=[0, 1])
        for r in part.itertuples():
            x, y = [
                times.loc[times[1].eq(k), 0].to_numpy(int) for k in [r.new, r.winner]
            ]
            state, gap = time_relation(x, y)
            counts[state] += 1
            counts["within_30"] += int(gap is not None and gap <= 30)
            counts["both_confirmed"] += int(r.audit == r.rival == "correct")
            counts["one_confirmed"] += int(
                (r.audit == "correct") ^ (r.rival == "correct")
            )
    return pd.DataFrame(
        [
            dict(
                dual=len(selected),
                **{
                    k: counts[k]
                    for k in (
                        "separate",
                        "within_30",
                        "shared_frame",
                        "overlapping_ranges",
                        "both_confirmed",
                        "one_confirmed",
                    )
                }
            )
        ]
    )


def sensitivity(tables, original, after):
    # No v2 time exists. Delete whole v1 pairs rather than isolated responses.
    change = set(after.loc[after.answer != after.prior, "pair"])
    paused = set(original.loc[original.pauses > 0, "pair"])
    conflict = set(original.loc[original.role == "C", "pair"])
    book = priority_table(tables, original)
    rows = []
    for name, exclude in [
        ("all_v1", set()),
        ("omit_changed_pairs", change),
        ("omit_changed_and_pause_pairs", change | paused),
        ("omit_all_conflict_pairs", conflict),
    ]:
        z = original[~original.pair.isin(exclude)]
        require(z.groupby("pair").size().eq(2).all(), "Unpaired comparison")
        stats = paired_effects(z).set_index("role").loc["all"]
        row = dict(
            scenario=name,
            pairs=len(z) // 2,
            staged_faster=int(stats.staged_faster),
            mean_delta_s=round(stats.mean_delta_s, 3),
            saved_fraction=round(stats.saved_fraction, 8),
        )
        # Same original quotas. Never fill in an unobserved layer.
        row.update(
            low_projected_min=np.nan,
            strata_projected_min=np.nan,
            projected_reduction=np.nan,
        )
        if set(z.role) == set(ROLES):
            projected = (
                projections(book, z).query("scenario=='mixed'").set_index("method")
            )
            row.update(
                low_projected_min=round(
                    projected.loc["low_score", "projected_s"] / 60, 2
                ),
                strata_projected_min=round(
                    projected.loc["strata", "projected_s"] / 60, 2
                ),
                projected_reduction=round(
                    projected.loc["strata", "saved_vs_low_fraction"], 6
                ),
            )
        rows.append(row)
    return pd.DataFrame(rows)


def run(folder, tracks, archive, answers, corrections):
    t = locked(folder)
    old = read_trial(answers, t["pilot"])
    new = validate_corrections(
        json.loads(corrections.read_text(encoding="utf-8-sig")), t["pilot"]
    )
    labels = held_reference(t["roster"], tracks, archive, VIDEOS)
    after, out = compare(old, new, labels)
    expected = correction_summary(new, labels).iloc[0]
    actual = out["questions"].iloc[1]
    for k in (
        "only_one",
        "both",
        "neither",
        "unresolved",
        "errors",
        "reference_unclear",
    ):
        require(expected[k] == actual[k], "V2 scorer mismatch")
    out["intervals"] = intervals(after, tracks)
    out["v1_sensitivity"] = sensitivity(t, old, after)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("locked", "tracks", "toolkit-zip", "answers", "corrections", "out"):
        p.add_argument("--" + key, required=True, type=Path)
    a = p.parse_args()
    result = run(a.locked, a.tracks, a.toolkit_zip, a.answers, a.corrections)
    a.out.mkdir(parents=True, exist_ok=False)
    for k, d in result.items():
        d.to_csv(
            a.out / (k + ".csv"),
            index=False,
            mode="x",
            lineterminator="\n",
            float_format="%.10g",
        )
        print(d.to_string(index=False))
