"""Reconstruct a completed cost_v2 export locally. No network writes or participant registry."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from chains import build, per_event, plan, summarize
from local_gate import extend

HERE = Path(__file__).resolve().parent
EXPORT = [
    "id",
    "sequence",
    "old",
    "new",
    "start",
    "status",
    "anchor_id",
    "answer",
    "view_ms",
    "edits",
]
ROLES = {"anchor": "queried", "auto": "suggested", "individual": "individual"}
KEYS = ["seq", "start", "new"]


def require(value, reason):
    if not value:
        raise ValueError(reason)


def check_export(frame, top):
    require(list(frame.columns) == EXPORT, "Use the original chain-review.csv headers")
    x = frame.rename(columns={"sequence": "seq"}).copy()
    for key in ["answer", "anchor_id"]:
        x[key] = x[key].fillna("")
    for name in ["old", "new", "start", "view_ms", "edits"]:
        v = pd.to_numeric(x[name], errors="raise")
        require(
            ((v % 1 == 0) & (v >= (-1 if name == "old" else 0))).all(),
            f"Invalid {name}",
        )
        x[name] = v.astype("int64")
    require(
        x.status.isin(["queried", "suggested", "individual", "scene_suggested"]).all(),
        "Incomplete or unsupported export: finish pending anchors before replay",
    )
    require(
        x.id.is_unique and not x.duplicated(["seq", "new"]).any(),
        "Duplicate ID or event",
    )
    answered = x.status.eq("queried")
    require(
        x.loc[answered, "answer"].isin(["same", "different", "uncertain"]).all(),
        "Missing answer",
    )
    require(
        x.loc[~answered, "answer"].isin(["", "same", "different", "uncertain"]).all(),
        "Invalid historical answer",
    )
    require(
        (x.loc[x.answer.eq(""), ["view_ms", "edits"]] == 0).all().all(),
        "Timing without an answer",
    )
    registry = top.loc[top.delay == 0, KEYS].merge(
        top.loc[top.delay == 2, KEYS + ["old"]],
        on=KEYS,
        how="left",
        validate="one_to_one",
    )
    registry.old = registry.old.fillna(-1).astype(int)
    registry["id"] = [f"V{i:04d}" for i in range(1, len(registry) + 1)]
    matched = registry.merge(
        x, on=["id", *KEYS, "old"], how="inner", validate="one_to_one"
    )
    require(
        len(matched) == len(registry) == len(x),
        "Event set or candidate identities differ from the reference",
    )
    return matched


def replay(frame, top):
    """Route on score and submitted answers before joining audit outcomes."""
    src = top.drop(columns="audit")
    x = check_export(frame, src)
    groups = build(src, 2, 0.25)
    keys = {(r.seq, r.new): r.id for r in x.itertuples()}
    answers = {
        (r.seq, r.new): r.answer == "same"
        for r in x.itertuples()
        if r.status == "queried"
    }
    consumed = set()

    def ask(e):
        k = (e.seq, e.new)
        require(
            k in answers and k not in consumed, "Answer path does not match algorithm"
        )
        consumed.add(k)
        return answers[k]

    rows = []
    for cid, g in enumerate(groups):
        for e, role, ref in plan(g, ask):
            rows.append((e.seq, e.new, e.old, cid, role, ref))
    require(consumed == set(answers), "Unreachable answer(s) in export")
    expanded = extend(rows, groups, answers)
    state = {k: ("individual", "") for k in keys}
    for s, n, _, _, role, ref in rows:
        state[s, n] = (ROLES[role], keys[s, ref] if ref is not None else "")
    bonus = {
        (s, n)
        for s, n, _, _, role, _ in expanded
        if role == "auto" and state[s, n][0] == "individual"
    }
    enabled = x.status.eq("scene_suggested").any()
    for r in x.itertuples():
        expected = (
            ("scene_suggested", "")
            if enabled and (r.seq, r.new) in bonus
            else state[r.seq, r.new]
        )
        require(
            expected == (r.status, r.anchor_id),
            f"Status or supporting anchor mismatch at {r.id}",
        )
    plain = per_event(top, 2, rows)
    extra = per_event(top, 2, expanded)
    audit = extra if enabled else plain
    out = x.merge(
        audit[KEYS + ["score", "audit", "chain"]], on=KEYS, validate="one_to_one"
    )
    out["source_audit"] = out.anchor_id.map(out.set_index("id").audit)
    out["extra_candidate"] = [(r.seq, r.new) in bonus for r in out.itertuples()]
    return out, bool(enabled), plain, extra


def summary_row(name, events, baseline):
    m = summarize(events)
    charge = events.role.ne("auto")
    aligned = (
        events[KEYS]
        .assign(manual=charge)
        .merge(baseline[KEYS + ["decision"]], on=KEYS, validate="one_to_one")
    )
    require(len(aligned) == len(events), "Baseline event set differs")
    previous = aligned.decision.eq("review")
    return dict(
        strategy=name,
        **m,
        removed=int((previous & ~aligned.manual).sum()),
        added=int((~previous & aligned.manual).sum()),
        saved=int(previous.sum() - m["review"]),
        reduction=1 - m["review"] / previous.sum(),
    )


def outcome_counts(x):
    return {
        k: int((x.audit == k).sum()) for k in ("correct", "wrong", "unknown", "returns")
    }


def paired_evidence(x, baseline):
    """Use the historical 5,000 prefix-cluster resamples. No policy refit."""
    simulation = pd.read_csv(HERE / "results/SORT30_d2_ledger.csv.gz")
    d = x.merge(baseline[KEYS + ["decision"]], on=KEYS, validate="one_to_one")
    d = d.merge(simulation[KEYS + ["role"]], on=KEYS, validate="one_to_one")
    require(len(d) == len(x), "Inconsistent comparison set")
    d["auto"] = d.status.isin(["suggested", "scene_suggested"])
    d["sim_auto"] = d.role.eq("auto")
    d["failed"] = d.auto & d.audit.ne("correct")
    d["review_fixed"] = d.decision.eq("review").astype(int)
    d["saved"] = d.review_fixed - (~d.auto).astype(int)
    tab = d.groupby(d.seq.str[:3])[["saved", "review_fixed", "failed", "auto"]].sum()
    ids = np.random.default_rng(6030).integers(len(tab), size=(5000, len(tab)))

    def interval(y, n):
        numer = tab[y].to_numpy()[ids].sum(axis=1)
        denom = tab[n].to_numpy()[ids].sum(axis=1)
        return (
            np.quantile(numer[denom > 0] / denom[denom > 0], [0.025, 0.975]).tolist()
            if (denom > 0).any()
            else None
        )

    stats = {
        "clusters": len(tab),
        "resamples": len(ids),
        "reduction_percentiles": interval("saved", "review_fixed"),
        "upper_percentiles": interval("failed", "auto"),
    }
    paired = (
        d.groupby(["sim_auto", "auto", "audit"]).size().rename("events").reset_index()
    )
    return (
        stats,
        paired,
        d.groupby("seq")[["review_fixed", "saved"]].sum().reset_index(),
    )


def analyze(csv, out, toolkit=None, pilot=None):
    src = pd.read_csv(csv, encoding="utf-8-sig", keep_default_na=False)
    top = pd.read_csv(HERE / "results/SORT30_top.csv.gz")
    x, enabled, base, extra = replay(src, top)
    baseline = pd.read_csv(HERE.parent / "results/SORT30_decisions.csv.gz").query(
        "method=='fixed2'"
    )
    target = extra if enabled else base
    q = x[x.status == "queried"]
    h = x[x.answer != ""]
    a = x[x.status.isin(["suggested", "scene_suggested"])]
    paired = [
        summary_row(name, t, baseline)
        for name, t in [("chain", base), ("extended", extra)]
    ]
    chosen = paired[int(enabled)]
    pending = len(x) - len(a) - len(q)
    measured = h.view_ms.sum() / 1000.0
    fixed = int((baseline.decision == "review").sum())
    delta = fixed - pending
    stats, change, video = paired_evidence(x, baseline)
    info = {
        "paired": stats,
        "events": len(x),
        "sequences": int(x.seq.nunique()),
        "anchors": len(q),
        "extension": enabled,
        "auto": len(a),
        "other_manual": pending,
        "manual_total": chosen["review"],
        "saved": chosen["saved"],
        "baseline": fixed,
        "answer_counts": {k: int(v) for k, v in q.answer.value_counts().items()},
        "historical_only": len(h) - len(q),
        "edits": int(h.edits.sum()),
        "seconds": measured,
        "active_anchor_seconds": q.view_ms.sum() / 1000.0,
        "mean": q.view_ms.mean() / 1000.0,
        "median": q.view_ms.median() / 1000.0,
        "p90": q.view_ms.quantile(0.9) / 1000.0,
        "p95": q.view_ms.quantile(0.95) / 1000.0,
        "above10_s": int((q.view_ms >= 10000).sum()),
        "above10_time_s": q.loc[q.view_ms >= 10000, "view_ms"].sum() / 1000.0,
        "break_even_sec": measured / delta if delta > 0 else None,
        "confirmed_denominator": int(a.audit.isin(["correct", "wrong"]).sum()),
        "auto_audit": outcome_counts(a),
        "user_audit": outcome_counts(q),
    }
    out.mkdir(exist_ok=True, parents=True)
    if toolkit:
        verify(x, toolkit, pilot, out)
    info_path = out / "summary.json"
    info_path.write_text(
        json.dumps(info, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8"
    )

    def write(df, filename):
        df.to_csv(
            out / filename, index=False, encoding="utf-8-sig", float_format="%.10g"
        )

    write(pd.DataFrame(paired), "comparison.csv")
    write(x, "events.csv")
    write(change, "vs_simulation.csv")
    write(
        a[a.audit.isin(["wrong", "unknown", "returns"])].sort_values(
            ["audit", "id"], ascending=[False, True]
        ),
        "exceptions.csv",
    )
    write(
        q.groupby(["answer", "audit"]).size().rename("n").reset_index(),
        "answers_by_audit.csv",
    )
    write(
        q.groupby("answer")
        .view_ms.agg(["size", "sum", "median", "mean", "max"])
        .reset_index(),
        "timing_ms.csv",
    )
    write(
        pd.DataFrame(
            [dict(seq=s, **summarize(g)) for s, g in target.groupby("seq")]
        ).merge(video, on="seq", validate="one_to_one"),
        "sequences.csv",
    )
    write(
        a.groupby(["source_audit", "audit"], dropna=False)
        .size()
        .rename("n")
        .reset_index(),
        "suggestions_by_source.csv",
    )
    print(json.dumps(info, indent=2, ensure_ascii=False))
    return info


def verify(x, toolkit, pilot, out):
    """Recompute strict matches and check two alternative protocols, for diagnosis only."""
    from tempfile import TemporaryDirectory

    sys.path.insert(0, str(HERE.parent))
    from diagnose import diagnose

    selected = x.loc[x.status != "individual"].copy()
    with TemporaryDirectory() as folder:
        path = Path(folder)
        table = selected.assign(
            method="adaptive", decision="accept", wait=2, candidate_audit=selected.audit
        )
        table[
            [
                "seq",
                "new",
                "old",
                "start",
                "method",
                "decision",
                "wait",
                "candidate_audit",
            ]
        ].to_csv(path / "SORT30_decisions.csv.gz", index=False)
        diagnose(toolkit, pilot, path)
        v = pd.read_csv(path / "SORT30_verification.csv")
    result = selected.merge(v, on=[*KEYS, "old"], validate="one_to_one")
    require(
        len(result) == len(selected) and (result.strict == result.audit).all(),
        "Audit reference mismatch",
    )
    result.to_csv(out / "verification.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--toolkit", type=Path)
    p.add_argument("--pilot", type=Path, default=HERE.parents[1] / "uavdt_pilot")
    args = p.parse_args()
    analyze(args.csv, args.out, args.toolkit, args.pilot)
