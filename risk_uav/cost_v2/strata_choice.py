"""Post-hoc audit of the original mutually exclusive conflict choices.

No observed answer is changed. Reference statuses are about candidate
identity only and must not create two direct successor links.
"""

from pathlib import Path
import argparse

from strata_time_analysis import (
    PAIR,
    locked,
    read_trial,
    held_reference,
    VIDEOS,
    pd,
    paired_effects,
)


def audit(tables, observations, labels):
    selected = tables["pool"].query("role=='C'")[PAIR + ["winner"]]
    rivals = labels[["seq", "old", "new", "audit"]].rename(
        columns={"new": "winner", "audit": "rival"}
    )
    all_conflicts = selected.merge(
        labels[PAIR + ["audit"]], on=PAIR, validate="one_to_one"
    ).merge(rivals, on=["seq", "old", "winner"], validate="many_to_one")
    trial = observations[observations.role == "C"][PAIR].merge(
        all_conflicts, on=PAIR, validate="one_to_one"
    )
    if len(selected) != len(all_conflicts) or len(trial) != 12:
        raise ValueError("Missing conflict")
    records = []
    for key, t in [("pool", all_conflicts), ("pilot", trial)]:
        a = t.audit == "correct"
        b = t.rival == "correct"
        known = t.audit.isin(["correct", "wrong"]) & t.rival.isin(["correct", "wrong"])
        records.append(
            dict(
                scope=key,
                n=len(t),
                both=(a & b).sum(),
                only_one=(known & (a ^ b)).sum(),
                neither=(known & ~a & ~b).sum(),
                unclear=(~known).sum(),
            )
        )
    paired = paired_effects(observations[observations.role != "C"])
    return {
        "posthoc_conflict_choices": pd.DataFrame(records),
        "posthoc_without_conflicts": paired[paired.role == "all"].assign(role="L+H"),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("locked", "answers", "tracks", "toolkit-zip", "out"):
        p.add_argument("--" + field, type=Path, required=True)
    a = p.parse_args()
    t = locked(a.locked)
    obs = read_trial(a.answers, t["pilot"])
    labels = held_reference(t["roster"], a.tracks, a.toolkit_zip, VIDEOS)
    results = audit(t, obs, labels)
    a.out.mkdir(parents=True, exist_ok=False)
    for k, d in results.items():
        d.to_csv(
            a.out / (k + ".csv"),
            mode="x",
            index=False,
            lineterminator="\n",
            float_format="%.10g",
        )
        print(d.to_string(index=False))
