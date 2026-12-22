"""Causal decisions on frozen tracker outputs. The planner never accepts a label array."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

DELAYS = np.array([0, 2, 5, 10])
BINS = np.arange(0.05, 1, 0.05)
METHODS = ("now", "fixed2", "fixed5", "fixed10", "first_pass", "adaptive")
FEATURES = [
    "delay",
    "gap",
    "shift",
    "forward",
    "speed",
    "noise",
    "age",
    "old_span",
    "scale",
    "old_score",
    "border",
    "size",
    "reverse",
    "residual",
    "speed_change",
    "jitter",
    "n",
    "missing",
    "score",
    "geom",
    "count",
    "relative",
]


def features(table):
    x = table.copy()
    peers = x.groupby(["seq", "new", "delay"]).geom
    x["count"] = peers.transform("size")
    x["relative"] = x.geom - peers.transform("max")
    return x[FEATURES].to_numpy(float)


@dataclass
class Events:
    keys: pd.DataFrame
    p: np.ndarray
    old: np.ndarray
    remaining: np.ndarray


def pack(df, scores, last_frames):
    """Top choice per deadline. Return the audit matrix separately."""
    x = df[["seq", "start", "new", "delay", "old", "audit"]].copy()
    x["p"] = scores
    x = x.sort_values(
        ["seq", "start", "new", "delay", "p", "old"],
        ascending=[True, True, True, True, False, True],
    )
    x = x.drop_duplicates(["seq", "new", "delay"])
    keys = x[x.delay == 0][["seq", "start", "new"]].reset_index(drop=True)
    index = pd.MultiIndex.from_frame(keys[["seq", "new"]])
    x = x.set_index(["seq", "new", "delay"])

    def wide(col, empty, dtype):
        return (
            x[col]
            .unstack()
            .reindex(index=index, columns=DELAYS)
            .fillna(empty)
            .to_numpy(dtype)
        )

    remaining = keys.seq.map(last_frames).to_numpy() - keys.start.to_numpy()
    return Events(keys, wide("p", -1, float), wide("old", -1, int), remaining), wide(
        "audit", "none", str
    )


def continuation(paths, q, cost):
    """Backward fitted values for waiting, estimated from cross-fitted training paths.

    Acceptance earns p-q, manual review earns 0. Missing next observations have zero
    future benefit. Rare states shrink toward no gain (10 pseudo-observations).
    """
    if cost < 0:
        raise ValueError("Negative wait cost")
    values = np.zeros((len(DELAYS), len(BINS) + 1))
    v = np.maximum(paths[:, -1] - q, 0.0)
    for j in range(len(DELAYS) - 2, -1, -1):
        i = np.digitize(paths[:, j], BINS)
        valid = paths[:, j] >= 0
        n = np.bincount(i[valid], minlength=values.shape[1])
        gains = np.bincount(i[valid], weights=v[valid], minlength=values.shape[1])
        values[j] = gains / (n + 10) - cost * (DELAYS[j + 1] - DELAYS[j])
        v = np.where(
            valid,
            np.maximum.reduce([np.zeros_like(v), paths[:, j] - q, values[j, i]]),
            0.0,
        )
    return values


def decide(events, method, q, wait_values=None):
    """Earliest stopping time, then causal one-to-one commitment. No GT inputs."""
    p = events.p
    if method in METHODS[:4]:
        j = np.full(len(p), METHODS.index(method), dtype=int)
    elif method in ("first_pass", "adaptive"):
        stop = (p < 0) | (p >= q)
        if method == "adaptive":
            if wait_values is None:
                raise ValueError("Adaptive policy needs learned continuation values")
            gain = wait_values[np.arange(p.shape[1]), np.digitize(p, BINS)]
            stop = (p < 0) | (gain <= np.maximum(0, p - q))
        stop[:, -1] = True
        j = stop.argmax(axis=1)
    else:
        raise ValueError(method)
    row = np.arange(len(p))
    score = p[row, j]
    old = events.old[row, j]
    accepted = score >= q
    waited = np.minimum(DELAYS[j], events.remaining)
    # If all candidates disappeared before the target deadline, stop at first audit
    # checkpoint with no candidates (or the end of the sequence).
    first_missing = np.where(p < 0, DELAYS, DELAYS[-1]).min(axis=1)
    waited = np.minimum(waited, first_missing)
    keys = events.keys
    end = keys.start.to_numpy() + waited
    sequence = keys.seq.to_numpy()
    order = np.lexsort((keys.new.to_numpy(), -score, end))
    used = set()
    conflict = np.zeros(len(p), bool)
    for k in order[accepted[order]]:
        key = (sequence[k], old[k])
        if key in used:
            accepted[k] = False
            conflict[k] = True
        else:
            used.add(key)
    return j, accepted, waited, conflict


def evaluate(events, audit, decision, detailed=False):
    j, accepted, waited, conflict = decision
    ix = np.arange(len(j)), j
    truth = audit[ix]
    if detailed:
        out = events.keys.copy()
        out["old"] = events.old[ix]
        out["score"] = events.p[ix]
        out["wait"] = waited
        out["decision"] = np.where(accepted, "accept", "review")
        out["conflict"] = conflict
        out["candidate_audit"] = truth
        return out
    auto = truth[accepted]
    counts = {
        k: int(np.sum(auto == k)) for k in ["correct", "wrong", "returns", "unknown"]
    }
    assert sum(counts.values()) == len(auto)
    return dict(
        events=len(j),
        auto=len(auto),
        review=len(j) - len(auto),
        **counts,
        wait_sum=int(waited.sum()),
        waited=int((waited > 0).sum()),
        conflicts=int(conflict.sum()),
    )
