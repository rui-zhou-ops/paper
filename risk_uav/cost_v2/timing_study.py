"""Balance a future timing pilot by video without any audit labels or participant data."""

import argparse
import itertools
import random
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
KEYS = ["slot", "reviewer", "seq", "method", "events"]
DURATIONS = [
    "setup_load_s",
    "anchor_s",
    "routine_s",
    "independent_audit_s",
    "correction_s",
]
META = ["manual_events", "completed"]


@lru_cache(None)
def matched_pairs(items):
    half = sum(row[1] for row in items) // 2

    def eligible():
        for selected in itertools.combinations(
            range(1, len(items)), len(items) // 2 - 1
        ):
            if items[0][1] + sum(items[i][1] for i in selected) != half:
                continue
            choices = {0, *selected}
            a = [item for j, item in enumerate(items) if j in choices]
            b = [item for j, item in enumerate(items) if j not in choices]
            yield tuple((pair, 0) for pair in zip(a, b, strict=True))

    return min(eligible(), key=lambda g: sum((a[1] - b[1]) ** 2 for (a, b), _ in g))


def schedule():
    data = pd.read_csv(HERE.parent / "data/SORT30_audit.csv", usecols=["seq", "events"])
    items = list(
        data.sort_values(["events", "seq"], ascending=[False, True]).itertuples(
            index=False, name=None
        )
    )
    if len(items) != 20 or data.seq.nunique() != 20 or data.events.sum() != 3356:
        raise ValueError("Expected the frozen 20-video cohort")
    rng = random.Random(6030)
    # Equal events and video counts, then minimize squared differences within pairs.
    groups = list(matched_pairs(tuple(items)))
    if rng.randrange(2):
        groups = [(pair, 1 - i) for pair, i in groups]
    rng.shuffle(groups)
    rows = []
    for j, (pair, i) in enumerate(groups):
        for s, idx in enumerate([i, 1 - i] if j % 2 == 0 else [1 - i, i]):
            seq, n = pair[idx]
            for r in ("A", "B"):
                method = "chain" if ((r == "A") == (idx == i)) else "fixed2"
                rows.append([1 + 2 * j + s, r, seq, method, n])
    return pd.DataFrame(rows, columns=KEYS).reindex(columns=KEYS + META + DURATIONS)


def analyze(frame):
    ref = schedule()
    ordered = frame.sort_values(["slot", "reviewer"]).reset_index(drop=True)
    if list(ordered.columns) != list(ref.columns) or not ordered[KEYS].equals(
        ref[KEYS]
    ):
        raise ValueError("The video allocation has changed")
    if not ordered.completed.eq(1).all():
        raise ValueError("Incomplete sessions")
    times = ordered[DURATIONS].apply(pd.to_numeric, errors="raise")
    if (
        not np.isfinite(times.to_numpy()).all()
        or (times < 0).any().any()
        or (times.sum(axis=1) <= 0).any()
    ):
        raise ValueError("Enter all durations, including explicit zeros")
    m = pd.to_numeric(ordered.manual_events, errors="raise")
    if not ((m >= 0) & (m <= ordered.events) & (m % 1 == 0)).all():
        raise ValueError("Invalid number of unique manual events")
    ordered["person_seconds"] = times.sum(axis=1)
    paired = ordered.pivot(index="seq", columns="method", values="person_seconds")
    paired["seconds_saved"] = paired.fixed2 - paired.chain
    paired["group"] = paired.index.str[:3]
    return paired.reset_index()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--template", type=Path)
    g.add_argument("--completed", type=Path)
    args = p.parse_args()
    if args.template:
        with args.template.open("x", encoding="utf8", newline="") as f:
            schedule().to_csv(f, index=False, lineterminator="\n")
    else:
        paired = analyze(pd.read_csv(args.completed))
        target = args.completed.with_name(args.completed.stem + "_paired.csv")
        with target.open("x", encoding="utf-8-sig", newline="") as f:
            paired.to_csv(f, index=False)
        print("Total seconds saved:", paired.seconds_saved.sum())
        print("Relative reduction:", paired.seconds_saved.sum() / paired.fixed2.sum())
