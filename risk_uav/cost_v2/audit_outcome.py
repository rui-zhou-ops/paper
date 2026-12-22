"""Analyze a completed, frozen audit locally without altering the sample or the original ledger."""

import argparse
import json
from pathlib import Path

import pandas as pd

from blind_audit import N, population, score
from replay_review import HERE, KEYS, outcome_counts, paired_evidence, replay, require


def partition(events, pool, reviewed, decision):
    """A completed audit charges inspected items once. Never interpret a partial audit as final."""
    pool, reviewed = set(pool), set(reviewed)
    require(
        decision["action"] in {"stop_pass", "stop_inconclusive"},
        "Complete the planned second look first",
    )
    require(
        events.id.is_unique
        and pool <= set(events.loc[events.status == "suggested", "id"]),
        "Pool outside original suggestions",
    )
    require(
        reviewed <= pool
        and len(reviewed) == decision["n"]
        and len(pool - reviewed) == decision["remaining"],
        "Incorrect sample",
    )
    z = events.copy()
    z["route"] = z.status.replace({"suggested": "targeted"})
    z.loc[z.id.isin(pool), "route"] = (
        "retained" if decision["action"] == "stop_pass" else "fallback"
    )
    z.loc[z.id.isin(reviewed), "route"] = "inspected"
    require(
        z.route.isin(
            ["individual", "queried", "targeted", "inspected", "retained", "fallback"]
        ).all(),
        "Unexpected routing",
    )
    return z


def summarize(folder, first, second=None):
    decision = score(folder, first, second)
    answers = pd.concat(
        [pd.read_csv(p, encoding="utf-8-sig") for p in [first, second] if p],
        ignore_index=True,
    )
    original = pd.read_csv(
        folder / "chain-review.csv", encoding="utf-8-sig", keep_default_na=False
    )
    events, extended, _, _ = replay(
        original, pd.read_csv(HERE / "results/SORT30_top.csv.gz")
    )
    require(not extended, "Unexpected extension")
    # Compare the re-created event identities and dependencies with the frozen enrollment file.
    cols = ["id", *KEYS, "old", "status", "anchor_id"]
    frozen = pd.read_csv(folder / "events.csv", keep_default_na=False)
    pd.testing.assert_frame_equal(
        events[cols].sort_values("id").reset_index(drop=True),
        frozen[cols].sort_values("id").reset_index(drop=True),
    )
    pool = population(folder)
    z = partition(events, pool, answers.id, decision)
    retained = z.route.eq("retained")
    baseline = pd.read_csv(HERE.parent / "results/SORT30_decisions.csv.gz").query(
        "method=='fixed2'"
    )
    paired = z.copy()
    paired["status"] = retained.map({True: "suggested", False: "individual"})
    stats, _, videos = paired_evidence(paired, baseline)
    manual = int((~retained).sum())
    fixed = int(baseline.decision.eq("review").sum())
    require(
        fixed == 2859 and len(pool) == N and fixed - manual == videos.saved.sum(),
        "Unexpected cohort",
    )
    if decision["action"] == "stop_pass":
        require(decision["manual_if_pass"] == manual, "Inconsistent workload")

    def breakdown(rows):
        return {
            "n": len(rows),
            **outcome_counts(rows),
            "strict_unconfirmed_fraction": float(rows.audit.ne("correct").mean())
            if len(rows)
            else None,
        }

    public = {
        "decision": decision,
        "sequences_sampled": int(answers.sequence.nunique()),
        "pool": breakdown(z[z.id.isin(pool)]),
        "sample": breakdown(z[z.route == "inspected"]),
        "retained": breakdown(z[retained]),
        "counts": {k: int(v) for k, v in z.route.value_counts().items()},
        "baseline": fixed,
        "manual": manual,
        "net_saved": fixed - manual,
        "reduction": 1 - manual / fixed,
        "sequences_reduced": int(videos.saved.gt(0).sum()),
        "sequences_increased": int(videos.saved.lt(0).sum()),
        "sensitivity": stats,
    }
    personal = {
        "answers": {k: int(v) for k, v in answers.answer.value_counts().items()},
        "view_ms": int(answers.view_ms.sum()),
        "mean_ms": float(answers.view_ms.mean()),
        "median_ms": float(answers.view_ms.median()),
        "edits": int(answers.edits.sum()),
    }
    return public, personal, videos, z[["id", *KEYS, "old", "route", "audit"]]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--first", type=Path, required=True)
    p.add_argument("--second", type=Path)
    p.add_argument("--out", type=Path, required=True, help="New private directory")
    opts = p.parse_args()
    public, personal, videos, ledger = summarize(opts.folder, opts.first, opts.second)
    opts.out.mkdir(parents=True, exist_ok=False)
    for name, v in [("summary", public), ("timing", personal)]:
        (opts.out / (name + ".json")).write_text(
            json.dumps(v, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
    videos.to_csv(opts.out / "video_cost.csv", index=False, encoding="utf-8-sig")
    ledger.to_csv(opts.out / "routes.csv", index=False, encoding="utf-8-sig")
    print(json.dumps(public, indent=2))
