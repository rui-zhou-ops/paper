"""Build prefix-only association evidence from UAVDT. GT is used for auditing only."""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DELAYS = (0, 2, 5, 10)
WINDOW = 30
GATE = 3.0


def stable_id(owners, observations, track_id):
    # Same criterion as the pilot, including partial support for short tracks.
    ids = [owners.get((int(t), track_id)) for t in observations[:, 0]]
    known = [i for i in ids if i is not None]
    return known[0] if len(known) >= 3 and len(set(known)) == 1 else None


def motion(track):
    t = track[:, 0]
    xy = track[:, 1:3]
    centered = t - t.mean()
    v = centered @ xy / max(1e-8, centered @ centered)
    intercept = xy.mean(0) - v * t.mean()
    jitter = np.linalg.norm(xy - intercept - t[:, None] * v, axis=1).mean()
    return v, intercept, jitter


def context(old, new_start, n_old):
    """All inputs are available when the new ID first appears. xy is the center."""
    t, x, y, _w, _h, score = old[-1]
    first = new_start[1:3]
    scale = max(8.0, np.linalg.norm((old[-1, 3:5] + new_start[3:5]) / 2))
    velocity, intercept, noise = motion(old)
    shift = np.linalg.norm(first - old[-1, 1:3]) / scale
    forward = np.linalg.norm(first - velocity * new_start[0] - intercept) / scale
    if min(shift, forward) > GATE:
        return None
    return {
        "gap": int(new_start[0] - t - 1),
        "shift": shift,
        "forward": forward,
        "speed": np.linalg.norm(velocity) / scale,
        "noise": noise / scale,
        "age": np.log1p(n_old),
        "old_span": t - old[0, 0],
        "scale": scale,
        "old_score": score,
        "border": min(x, y, 1024 - x, 540 - y) / scale,
    }


def evidence(old, new, base, delay, window=WINDOW):
    """new must be a prefix. Never estimate reverse velocity from one box."""
    t = new[0, 0]
    if new[-1, 0] > t + delay or old[-1, 0] >= t:
        raise ValueError("Future observation in feature input")
    size = np.abs(np.log(new[:, 3:5].mean(0) / old[-1, 3:5])).mean()
    scale = base["scale"]
    v, b, _ = motion(old)
    residual = np.linalg.norm(new[:, 1:3] - new[:, :1] * v - b, axis=1).mean() / scale
    reverse = speed_change = jitter = -1.0
    err = base["forward"]
    if len(new) >= 2:
        u, a, jitter = motion(new)
        reverse = np.linalg.norm(u * old[-1, 0] + a - old[-1, 1:3]) / scale
        err = (base["forward"] + reverse) / 2
        speed_change = np.linalg.norm(u - v) / scale
        jitter /= scale
    return dict(
        **base,
        size=size,
        reverse=reverse,
        residual=residual,
        speed_change=speed_change,
        jitter=jitter,
        n=len(new),
        missing=delay + t - new[-1, 0],
        score=new[:, 5].mean(),
        geom=np.exp(-err - size - base["gap"] / window),
    )


def group_tracks(data):
    by_id = defaultdict(list)
    for t, idx, (x, y, r, b), extra in data:
        by_id[idx].append(
            (t, (x + r) / 2, (y + b) / 2, r - x, b - y, extra[0] if extra else 1.0)
        )
    return {k: np.array(sorted(v), dtype=float) for k, v in by_id.items()}


def replay(tracks, owners, last_frame, window=WINDOW):
    """First appearance events. Keep only old IDs absent from the current frame."""
    starts = defaultdict(list)
    observed = defaultdict(list)
    for k, tr in tracks.items():
        starts[int(tr[0, 0])].append(k)
        for j, t in enumerate(tr[:, 0]):
            observed[int(t)].append((k, j + 1))
    active = {}
    records = []
    totals = defaultdict(int)
    for t in sorted(observed):
        active = {
            k: n for k, n in active.items() if t - tracks[k][n - 1, 0] <= window + 1
        }
        active.update(observed[t])
        for k in sorted(starts[t]):
            totals["starts"] += 1
            future = tracks[k]
            new_owner = stable_id(owners, future[:5], k)
            reachable = retained = False
            pool = 0
            for i, n in active.items():
                if n < 5 or tracks[i][n - 1, 0] >= t:
                    continue
                past = tracks[i][n - 5 : n]
                old_owner = stable_id(owners, past, i)
                # Used only for labels or to remove a candidate AFTER a return is seen.
                returns = tracks[i][n, 0] if n < len(tracks[i]) else np.inf
                if np.isfinite(returns):
                    audit = "returns"
                elif new_owner is None or old_owner is None:
                    audit = "unknown"
                else:
                    audit = "correct" if new_owner == old_owner else "wrong"
                reachable |= audit == "correct"
                base = context(past, future[0], n)
                if base is None:
                    continue
                retained |= audit == "correct"
                pool += 1
                for d in DELAYS:
                    if t + d > last_frame or returns <= t + d:
                        break
                    prefix = future[
                        : np.searchsorted(future[:, 0], t + d, side="right")
                    ]
                    records.append(
                        dict(
                            start=t,
                            new=k,
                            old=i,
                            delay=d,
                            audit=audit,
                            **evidence(past, prefix, base, d, window),
                        )
                    )
            totals["eligible_gt"] += int(reachable)
            totals["gated_gt"] += int(retained)
            totals["events"] += int(pool > 0)
            totals["multi"] += int(pool > 1)
            totals["pairs"] += pool
    return pd.DataFrame(records), totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=ROOT.parent / "uavdt_pilot")
    parser.add_argument("--toolkit", type=Path)
    parser.add_argument("--tracker", choices=["SORT", "ByteTrack"], default="SORT")
    parser.add_argument("--output", type=Path, default=ROOT / "data")
    parser.add_argument("--window", type=int, choices=(30, 90), default=30)
    args = parser.parse_args()
    manifest = json.loads(
        (args.pilot / "data/modern_tracker/manifest.json").read_text()
    )
    sys.path.insert(0, str(args.pilot.resolve()))
    from analyze import load_tracks, rows
    from association import match_frame

    toolkit = args.toolkit or args.pilot / "data/official_toolkit"
    sort = toolkit / "RES_MOT/FRCNN/SORT"
    path = sort if args.tracker == "SORT" else args.pilot / "data/modern_tracker"
    seqs = sorted(f.stem for f in sort.glob("M*.txt"))
    if len(seqs) != 20:
        raise ValueError("Expected 20 official UAVDT SORT sequences")
    frames, summary = [], []
    for seq in seqs:
        gt = load_tracks(toolkit / "GT" / f"{seq}_gt.txt")
        pred = load_tracks(path / f"{seq}.txt")
        owners = {}
        for t in sorted(gt.keys() & pred.keys()):
            for g, p in match_frame(gt[t], pred[t]).items():
                owners[t, p] = g
        tracks = group_tracks(rows(path / f"{seq}.txt"))
        # Timeline from the archived tracker manifest, includes trailing empty frames.
        last_frame = next(
            s["frames"] for s in manifest["sequences"] if s["sequence"] == seq
        )
        assert max(pred) <= last_frame
        df, stats = replay(tracks, owners, last_frame, args.window)
        df.insert(0, "seq", seq)
        frames.append(df)
        summary.append(
            dict(
                seq=seq,
                frames=last_frame,
                boxes=sum(map(len, pred.values())),
                matched=len(owners),
                **stats,
            )
        )
        print(seq, len(owners), dict(stats), flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(summary).to_csv(
        args.output / f"{args.tracker}{args.window}_audit.csv", index=False
    )
    pd.concat(frames).to_csv(
        args.output / f"{args.tracker}{args.window}.csv.gz",
        index=False,
        float_format="%.10g",
        compression={"method": "gzip", "mtime": 0},
    )


if __name__ == "__main__":
    main()
