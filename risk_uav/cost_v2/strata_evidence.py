"""Post-score diagnostics only. Never reselect candidates or change the strict target."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from strata import PAIR, VIDEOS, locked, pd, require, utilities
from separation_eval import held_reference, match_frame, group_tracks, load_tracks, rows
from strata_eval import annotate, auto_summary


def matched_orders(m, queues):
    """Hold video and role slot counts fixed, change only within-role order."""
    primary = queues[queues.scenario == "primary"]
    records = []
    for (seq, role), v in m[m.schedulable].groupby(["seq", "role"]):
        ranks = utilities(v)
        base = primary[(primary.seq == seq) & (primary.role == role)]
        for quota in ("strata", "low_score"):
            n = base.method.eq(quota).sum()
            for order, g in ranks.items():
                if order == "free":
                    continue
                t = v.loc[g.sort_values(ascending=False, kind="stable").index[:n]]
                records.append(
                    dict(
                        seq=seq,
                        role=role,
                        quota=quota,
                        order=order,
                        n=n,
                        hits=t.hit.sum(),
                    )
                )
    return (
        pd.DataFrame(records)
        .groupby(["quota", "order", "role"], as_index=False)[["n", "hits"]]
        .sum()
    )


def audit_floor(automatic):
    """Optimistic minimum removed if every return can target a failed item."""
    x = automatic.loc[
        automatic.auto > 0, ["method", "auto", "manual", "correct"]
    ].copy()
    f = x.auto - x.correct
    x["min_return"] = ((10 * f - x.auto + 8) // 9).clip(lower=0)
    x["remaining_auto"] = x.auto - x.min_return
    x["min_manual"] = x.manual + x.min_return
    x["nonempty"] = x.remaining_auto > 0
    return x


def state(a, k, owner):
    ids = [owner.get((int(t), k)) for t in a[:, 0]]
    valid = [i for i in ids if i is not None]
    if len(a) < 3:
        return "short"
    if not valid:
        return "zero"
    if len(set(valid)) > 1:
        return "mixed"
    if len(valid) < 3:
        return "few"
    return "stable"


def diagnose(tables, folder, archive):
    labels = held_reference(tables["roster"], folder, archive, VIDEOS)
    a = tables["automatic"]
    study = a[
        a.method.isin(["fixed2", "score", "split", "protected", "global14"])
    ].merge(labels[PAIR + ["audit"]], on=PAIR, validate="many_to_one")
    m = annotate(tables, labels)
    all_rows = pd.concat(
        [study, m[PAIR + ["audit", "role"]].rename(columns={"role": "method"})]
    )
    results = []
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        for s, v in all_rows.groupby("seq"):
            gtfile = Path(tmp) / (s + "_gt.txt")
            gtfile.write_bytes(z.read("UAV-benchmark-MOTD_v1.0/GT/" + gtfile.name))
            gt = load_tracks(gtfile)
            path = folder / s / "sort.txt"
            tr = load_tracks(path)
            traj = group_tracks(rows(path))
            owner = {}
            for t in gt.keys() & tr.keys():
                for g, k in match_frame(gt[t], tr[t], iou_threshold=0.5).items():
                    owner[t, k] = g
            for r in v.itertuples():
                prev = traj[r.old]
                x = state(prev[prev[:, 0] < r.start][-5:], r.old, owner)
                y = state(traj[r.new][:5], r.new, owner)
                if r.audit != "returns":
                    require(
                        (x == "stable" and y == "stable")
                        == (r.audit in ("correct", "wrong")),
                        "Mismatch with strict decision",
                    )
                if r.audit != "unknown":
                    continue
                # A mutually exclusive partition, with additional endpoint detail.
                reason = next(
                    k for k in ("short", "zero", "mixed", "few") if k in (x, y)
                )
                results.append(
                    dict(
                        seq=s,
                        method=r.method,
                        reason=reason,
                        old_state=x,
                        new_state=y,
                        both_zero=int(x == y == "zero"),
                    )
                )
    data = pd.DataFrame(results)
    count = data.groupby(["method", "reason"]).size().unstack(fill_value=0)
    count["unknown"] = count.sum(axis=1)
    count["both_zero"] = data.groupby("method").both_zero.sum()
    count = count.reindex(
        columns=["short", "zero", "mixed", "few", "unknown", "both_zero"], fill_value=0
    )
    detail = data.groupby(["method", "old_state", "new_state"]).size().rename("n")
    return {
        "posthoc_evidence": count.reset_index(),
        "posthoc_endpoints": detail.reset_index(),
        "posthoc_matched": matched_orders(m, tables["queues"]),
        "posthoc_floor": audit_floor(auto_summary(tables, labels)[0]),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("tracks", "locked", "out", "toolkit-zip"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    result = diagnose(locked(args.locked), args.tracks, args.toolkit_zip)
    args.out.mkdir(parents=True, exist_ok=False)
    for k, d in result.items():
        d.to_csv(args.out / (k + ".csv"), index=False, mode="x", lineterminator="\n")
    print(result["posthoc_evidence"].to_string(index=False))
