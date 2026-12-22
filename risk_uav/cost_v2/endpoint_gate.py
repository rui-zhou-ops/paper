"""Evaluate the frozen endpoint protocol; never train on the participant's responses."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from chains import build
from replay_review import HERE, KEYS, ROLES, outcome_counts, require
from review_followup import flags

GRID = [0.0, *[i / 100 for i in range(50, 96, 5)], 0.98]
MODES = ["chain", "with_anchor", "plus_singletons", "both"]
RESULTS = HERE / "results"


def load(events):
    if events:
        d = pd.read_csv(events, usecols=[*KEYS, "id", "status", "anchor_id", "old"])
        require(not d.status.eq("scene_suggested").any(), "Use plain chain replay")
        require(d.status.isin(list(ROLES.values())).all(), "Invalid status")
    else:
        d = pd.read_csv(RESULTS / "SORT30_d2_ledger.csv.gz")
        d["id"] = [f"V{i:04d}" for i in range(1, len(d) + 1)]
        lookup = {(r.seq, r.new): r.id for r in d.itertuples()}
        d["anchor_id"] = [lookup.get((r.seq, r.anchor_new)) for r in d.itertuples()]
        d["status"] = d.role.map(ROLES)
        d.old = d.old.fillna(-1).astype(int)
        d = d[[*KEYS, "id", "status", "anchor_id", "old"]]
    top = pd.read_csv(RESULTS / "SORT30_top.csv.gz")
    base = pd.read_csv(HERE.parent / "results/SORT30_decisions.csv.gz").query(
        "method=='fixed2'"
    )
    d = d.merge(base[KEYS + ["decision"]], on=KEYS, validate="one_to_one")
    require(len(d) == len(base) == 3356 and d.id.is_unique, "Event registry mismatch")
    reference = top.loc[top.delay.eq(2), [*KEYS, "old", "identity", "audit"]]
    d = d.merge(reference, on=[*KEYS, "old"], validate="one_to_one", how="left")
    require(d.audit.isna().eq(d.old.eq(-1)).all(), "Candidate mismatch")
    return d, top.drop(columns="audit")


def attach(d, top, scores):
    require("audit" not in d and "audit" not in top, "Unexpected label in routing")
    singles = {(g[0].seq, g[0].new) for g in build(top, 2, 0.25) if len(g) == 1}
    d = d.copy()
    d["singleton"] = [(r.seq, r.new) in singles for r in d.itertuples()]
    require(d.loc[d.singleton, "status"].eq("individual").all(), "Inconsistent chain")
    for k, side in enumerate(["old", "new"]):
        tab = scores.loc[scores["head"].eq(k), ["seq", "tid", "frame", "quality"]]
        tab = tab.rename(
            columns={
                "tid": side,
                "quality": side + "_quality",
                "frame": side + "_frame",
            }
        )
        d = d.merge(tab, on=["seq", side], how="left", validate="many_to_one")
    require(d.start.eq(d.new_frame).all(), "Inconsistent start")
    require(d.old_quality.isna().eq(d.old.eq(-1)).all(), "Missing predecessor quality")
    d["support"] = np.minimum(d.old_quality, d.new_quality)
    # Do not link simultaneously present IDs on a fully observed offline video.
    d.loc[d.old_frame >= d.start, "support"] = 0.0
    byid = d.set_index("id")
    d["anchor_start"] = d.anchor_id.map(byid.start)
    d["anchor_support"] = d.anchor_id.map(byid.support)
    s = d.loc[d.status.eq("suggested")]
    require(
        s[["support", "anchor_support", "anchor_start", "identity"]]
        .notna()
        .all()
        .all(),
        "Missing score or anchor",
    )
    require(
        (s.anchor_id.map(byid.seq) == s.seq).all()
        and s.anchor_id.map(byid.status).eq("queried").all(),
        "Invalid support",
    )
    return d


def choose(d, mode, q, identity=0.95):
    require(mode in MODES, "Bad gate mode")
    s = d[d.status.eq("suggested")].copy()
    s["observable"] = s.support
    if mode in ("with_anchor", "both"):
        s["observable"] = np.minimum(s.support, s.anchor_support)
    accepted = flags(s, identity, q)
    core = set(accepted.loc[~accepted.blocked, "id"])
    extra = set()
    if mode in ("plus_singletons", "both"):
        ok = d.singleton & (d.identity >= identity) & (d.support >= q)
        extra = set(d.loc[ok, "id"])
    return core, extra


def evaluate(d, ids):
    a = d[d.id.isin(ids)]
    require(len(a) == len(ids) and a.audit.notna().all(), "Missing audit")
    n = len(a)
    m = outcome_counts(a)
    manual = len(d) - n
    saved = int(d.decision.eq("review").sum()) - manual
    return dict(
        auto=n,
        review=manual,
        saved=saved,
        **m,
        upper=(n - m["correct"]) / n if n else None,
        meets_both=bool(n and (n - m["correct"]) * 10 <= n and saved > 0),
    )


def experiment(events, scores, out):
    raw, top = load(events)
    d = attach(raw.drop(columns=["audit", "decision"]), top, pd.read_csv(scores))
    rows = []
    breakdown = []
    for mode, q, identity in [("chain", 0, 0)] + [
        (m, q, 0.95) for m in MODES for q in GRID
    ]:
        core, extra = choose(d, mode, q, identity)
        row = {
            "mode": mode,
            "identity": identity,
            "threshold": q,
            "chain": len(core),
            "added": len(extra),
        }
        rows.append(dict(**row, **evaluate(raw, core | extra)))
        if q == 0.90:
            for source, ids in [("chain", core), ("singleton", extra)]:
                subset = raw[raw.id.isin(ids)]
                for seq in sorted(raw.seq.unique()):
                    a = subset[subset.seq.eq(seq)]
                    breakdown.append(
                        dict(
                            mode=mode,
                            source=source,
                            seq=seq,
                            auto=len(a),
                            **outcome_counts(a),
                        )
                    )
    name = "replay" if events else "simulation"
    out.mkdir(exist_ok=True, parents=True)
    results = pd.DataFrame(rows)
    for suffix, table in [("grid", results), ("strata", pd.DataFrame(breakdown))]:
        table.to_csv(
            out / f"endpoint_{name}_{suffix}.csv", index=False, float_format="%.10g"
        )
    print(
        results[
            (results.threshold == 0.90) | (results.threshold == 0) | results.meets_both
        ].to_string(index=False)
    )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--events",
        type=Path,
        help="Optional private events.csv created by replay_review.py",
    )
    p.add_argument("--scores", type=Path, default=RESULTS / "endpoint_scores.csv")
    p.add_argument("--out", type=Path)
    opts = p.parse_args()
    if opts.events and not opts.out:
        p.error("Set a private output directory for a replay")
    experiment(opts.events, opts.scores, opts.out or RESULTS)
