"""Retrospective audit of accepted SORT30 links. Never feed these outcomes into policy.py."""

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent


def side_status(ids):
    found = [v for v in ids if v is not None]
    if len(set(found)) > 1:
        return "conflict", None
    if len(found) < 3:
        return ("unmatched" if not found else "low_support"), None
    return "known", found[0]


def diagnose(toolkit, pilot, results):
    sys.path.insert(0, str(pilot.resolve()))
    from analyze import load_tracks, rows
    from association import match_frame

    data = pd.read_csv(results / "SORT30_decisions.csv.gz")
    data = data[(data.method == "adaptive") & (data.decision == "accept")]
    records = []
    for seq, events in data.groupby("seq"):
        tracks = load_tracks(toolkit / f"RES_MOT/FRCNN/SORT/{seq}.txt")
        ignored = {}
        for t, _, box, _ in rows(toolkit / f"GT/{seq}_gt_ignore.txt"):
            ignored.setdefault(t, []).append(box)

        def fraction(t, tid, tracks=tracks, ignored=ignored):
            l, y, r, b = tracks[t][tid]
            return max(
                (
                    max(0, min(r, z) - max(l, x))
                    * max(0, min(b, v) - max(y, u))
                    / ((r - l) * (b - y))
                    for x, u, z, v in ignored.get(t, [])
                ),
                default=0.0,
            )

        by_track = {}
        for t in sorted(tracks):
            for i in tracks[t]:
                by_track.setdefault(i, []).append(t)
        spans = {}
        required = set()
        for r in events.itertuples():
            a = [t for t in by_track[r.old] if t < r.start][-5:]
            b = by_track[r.new][:5]
            spans[r.new] = (a, b)
            required.update(a + b)
        matches = {}
        for suffix, limit, protocol in [
            ("gt", 0.5, "strict"),
            ("gt", 0.3, "loose"),
            ("gt_whole", 0.5, "whole"),
        ]:
            truth = load_tracks(toolkit / f"GT/{seq}_{suffix}.txt")
            matches[protocol] = {
                (t, p): g
                for t in required
                for g, p in match_frame(
                    truth[t], tracks[t], iou_threshold=limit
                ).items()
            }
        for r in events.itertuples():
            a, b = spans[r.new]
            record = {
                "seq": seq,
                "old": r.old,
                "new": r.new,
                "start": r.start,
                "gap": r.start - a[-1] - 1,
                "wait": r.wait,
                "n_after": len(b),
            }
            record["ignore_pre"] = sum(fraction(t, r.old) >= 0.5 for t in a)
            record["ignore_post"] = sum(fraction(t, r.new) >= 0.5 for t in b)
            for protocol, lookup in matches.items():
                sa, i = side_status([lookup.get((t, r.old)) for t in a])
                sb, j = side_status([lookup.get((t, r.new)) for t in b])
                if protocol == "strict":
                    record.update(before=sa, after=sb)
                verdict = (
                    "unknown"
                    if i is None or j is None
                    else ("correct" if i == j else "wrong")
                )
                record[protocol] = (
                    "returns" if by_track[r.old][-1] >= r.start else verdict
                )
            assert r.candidate_audit == record["strict"]
            records.append(record)
    audit = pd.DataFrame(records)
    audit.to_csv(results / "SORT30_verification.csv", index=False)
    for col in ["loose", "whole"]:
        print(pd.crosstab(audit.strict, audit[col]))
    print(pd.crosstab(audit.before, audit.after))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=ROOT.parent / "uavdt_pilot")
    parser.add_argument("--toolkit", type=Path, required=True)
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    diagnose(args.toolkit, args.pilot, args.results)
