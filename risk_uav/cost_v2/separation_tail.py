"""Post-hoc only: where did the identity errors go before the 0.25 gate?

Keep automatic suggestions unchanged. Analyze only deconflicted low-score
events already directed to manual review, without inferring a human verdict.
"""

import argparse
from pathlib import Path

from separation import (
    datasets,
    RES,
    PAIR,
    EVENT,
    pd,
    ranked,
    estimates,
    original_scores,
    unlabeled,
    require,
    queues,
)
from separation_eval import locked, held_reference, score


def diagnosis(path, tracks=None, archive=None):
    cohort, t = locked(path)
    raw, base, full = datasets("SORT30")
    if cohort == "held":
        keys, geo, x = unlabeled(tracks)
        top = original_scores(raw, base, full, keys, geo, x)
        risks = estimates(raw, full, keys, x, True)
    else:
        frozen = pd.read_csv(RES / "SORT30_top.csv.gz")
        top = frozen.loc[frozen.delay == 2, PAIR + ["score", "identity"]]
        risks = estimates(raw, full, raw.drop(columns="audit"), full, False)
    first = top.sort_values(
        [*EVENT, "score", "old"], ascending=[True, True, True, False, True]
    ).drop_duplicates(EVENT)
    unique = ranked(first, "score").drop_duplicates(["seq", "old"])
    paired = unique.merge(risks, on=PAIR, validate="one_to_one")
    check = paired.loc[
        paired.score >= 0.25, t["pool"].columns.drop("eligible")
    ].reset_index(drop=True)
    pd.testing.assert_frame_equal(
        check, t["pool"][check.columns], atol=1e-12, rtol=1e-12
    )
    tail = paired[paired.score < 0.25].copy()
    require(
        tail.merge(t["automatic"].query("method=='split'"), on=EVENT).empty,
        "A tail event was automatically selected",
    )
    tail["eligible"] = False
    tasks = queues(tail)
    labels = (
        held_reference(t["roster"], tracks, archive)
        if cohort == "held"
        else raw.loc[raw.delay == 2, PAIR + ["audit"]]
    )
    # Reuse the same scoring functions, retaining only the tail priority diagnostic.
    result = score(dict(t, pool=tail, queues=tasks), labels)
    stages = []
    for name, part in [
        ("top_two_frame", first),
        ("deconflicted", paired),
        ("manual_below025", tail),
        ("screened", check),
    ]:
        z = part.merge(labels, on=PAIR, validate="one_to_one")
        require(len(z) == len(part), "Missing label")
        stages.append(
            dict(
                stage=name,
                n=len(z),
                **{
                    v: int(z.audit.eq(v).sum())
                    for v in ("correct", "wrong", "returns", "unknown")
                },
            )
        )
    out = {"stages": pd.DataFrame(stages)}
    for k in ("priority", "priority_by_video", "sensitivity", "calibration"):
        out[k] = result[k].query("pool=='wide'").assign(pool="manual_below025")
    return cohort, out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--locked", type=Path, required=True)
    p.add_argument("--tracks", type=Path)
    p.add_argument("--toolkit-zip", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    cohort, results = diagnosis(a.locked, a.tracks, a.toolkit_zip)
    a.out.mkdir(parents=True, exist_ok=False)
    for key, t in results.items():
        t.to_csv(
            a.out / f"{cohort}_posthoc_{key}.csv",
            index=False,
            mode="x",
            lineterminator="\n",
            float_format="%.10g",
        )
        if key in ("priority", "stages", "sensitivity"):
            print(t.to_string(index=False))
