"""Retrospective comparison on SORT30, before sampling. Aggregate output only."""

import argparse
from pathlib import Path

import pandas as pd

from chains import build, plan
from replay_review import HERE, KEYS, outcome_counts, replay, require
from review_followup import flags, scored

BUDGET = 657  # Size of the original pre-audit population, not a fitted threshold.
PAIR = KEYS + ["old"]


def controls(features, quotas=None):
    """Keep chain structure but remove answer-dependent routing, then remove chains."""
    groups = build(features, 2, 0.25)
    rows = []
    for group in groups:
        # Every anchor still goes to manual review. Its verdict no longer gates neighbors.
        for e, role, ref in plan(group, lambda _: True):
            rows.append((e.seq, e.start, e.new, e.old, role, ref))
    pool = pd.DataFrame(rows, columns=[*PAIR, "role", "ref"])
    two = features.loc[features.delay.eq(2)]
    pool = pool.merge(two, on=PAIR, validate="one_to_one", how="left")
    require(
        pool[["identity", "observable", "score"]].notna().all().all(), "Missing score"
    )
    neighbors = pool.loc[pool.role.eq("auto")].copy()
    neighbors["id"] = list(zip(neighbors.seq, neighbors.new))
    neighbors["anchor_id"] = list(zip(neighbors.seq, neighbors.ref.astype(int)))
    starts = {(e.seq, e.new): e.start for e in pool.itertuples() if e.role == "anchor"}
    neighbors["anchor_start"] = [starts[key] for key in neighbors.anchor_id]
    gated = flags(neighbors, 0.95)
    # All deconflicted candidates, including singletons. No roles used in the ranking.
    eligible = pool.loc[pool.identity.ge(0.95) & pool.score.ge(0.4)]
    ranked = eligible.sort_values(["score", *KEYS], ascending=[False, True, True, True])
    require(len(ranked) >= BUDGET, "Insufficient eligible pairs")
    menus = {
        "ignore_feedback": gated.loc[~gated.blocked, PAIR],
        "score_only": ranked.head(BUDGET)[PAIR],
    }
    if quotas is not None:
        # The observed number of suggestions per video is a post-hoc matching variable.
        ranks = ranked.groupby("seq").cumcount()
        matched = ranked.loc[ranks < ranked.seq.map(quotas).fillna(0), PAIR]
        require(
            matched.seq.value_counts().to_dict() == quotas.to_dict(),
            "Could not match the per-video counts",
        )
        menus["score_within_video"] = matched
    return menus


def compare(top, original=None):
    quotas = None
    menus = {}
    total = int(top.delay.eq(0).sum())
    if original is not None:
        events, extended, _, _ = replay(original, top)
        require(not extended, "Expected the original plain chain export")
        gated = flags(scored(events, top), 0.95)
        kept = gated.loc[~gated.blocked, PAIR]
        require(len(kept) == BUDGET, "Unexpected reference cohort size")
        menus["observed"] = kept
        quotas = kept.seq.value_counts()
    menus.update(controls(top.drop(columns="audit"), quotas))
    outcomes = top.loc[top.delay.eq(2), [*PAIR, "audit"]].set_index(
        PAIR, verify_integrity=True
    )
    sets = {key: pd.MultiIndex.from_frame(x) for key, x in menus.items()}
    if original is not None:
        for key in menus:
            if key == "observed":
                continue
            sets["observed_only_vs_" + key] = sets["observed"].difference(sets[key])
            sets[key + "_only_vs_observed"] = sets[key].difference(sets["observed"])
    rows = []
    for name, pairs in sets.items():
        require(pairs.is_unique, "Duplicate pairs")
        counts = outcome_counts(outcomes.loc[pairs])
        n = len(pairs)
        require(n == sum(counts.values()), "Unknown reference outcome")
        rows.append(
            dict(
                rule=name,
                pairs=n,
                **counts,
                manual=total - n if name in menus else None,
                conservative=round(1 - counts["correct"] / n, 6) if n else None,
            )
        )
    return pd.DataFrame(rows).astype({"manual": "Int64"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", type=Path, help="Optional private chain-review.csv")
    args = parser.parse_args()
    source = (
        pd.read_csv(args.review, encoding="utf-8-sig", keep_default_na=False)
        if args.review
        else None
    )
    print(
        compare(pd.read_csv(HERE / "results/SORT30_top.csv.gz"), source).to_csv(
            index=False
        ),
        end="",
    )
