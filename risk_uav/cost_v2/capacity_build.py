"""Node 25A. Read only archived node 24/25 predictions, tracking and GT text.

Never reads images, trial/answer files, clock models or historical choices.
Writes video-level summaries and optimal value functions to a new directory.
"""

from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
from itertools import accumulate
import json
from pathlib import Path
from types import SimpleNamespace

from capacity import (
    LIMIT,
    NAMES,
    RESULTS,
    UNIT,
    capacity,
    cells,
    check,
    layers,
    profile,
    read,
    support,
    ticks,
    write_new,
)


def locked(base, public, folder, key):
    digest = json.loads((public / folder / "lock.json").read_text("ascii"))[key]
    file = base / folder / (key + ".csv")
    check(sha256(file.read_bytes()).hexdigest() == digest, "Changed " + key)
    return read(file)


def graphs(base, public):
    roster = {}
    for row in locked(base, public, "locked", "roster"):
        for key in ("events", "frames", "raw_width", "raw_height", "width"):
            row[key] = int(row[key])
        check(row["seq"] not in roster, "Duplicate sequence")
        roster[row["seq"]] = SimpleNamespace(**row)
    check(set(roster) == {r["seq"] for r in read(public / "members.csv")}, "Manifest")
    spans = {
        (r["seq"], int(r["track"])): (int(r["first"]), int(r["last"]), int(r["length"]))
        for r in locked(base, public, "locked", "spans")
    }
    loss = {s: {} for s in roster}
    identity = {s: {} for s in roster}
    for r in locked(base, public, "pred", "calibrated"):
        s, i, j = r["seq"], int(r["old"]), int(r["new"])
        a, b = spans[s, i], spans[s, j]
        check(
            int(r["start"]) == b[0]
            and 0 <= b[0] - a[1] - 1 <= 30
            and a[2] >= 5
            and b[2] >= 3
            and (i, j) not in loss[s],
            "Invalid edge",
        )
        check(ticks(r["scene"]) <= ticks(r["scene_strict_ok"]), "Scene bound")
        loss[s][i, j] = UNIT - ticks(r["scene"])
        identity[s][i, j] = UNIT - ticks(r["scene_strict_ok"])
    return roster, loss, identity


def endpoint_labels(base, r, reader, edges):
    # Only already ordered eligible links. Old track never returns, so its last five
    # observations equal the original past window. Use ALL tracks to check skips.
    from unify_eval import (
        reference,
        match_frame,
        load_tracks,
        group_tracks,
        rows,
        stable_id,
        supported,
        skipped,
    )

    s = r.seq
    file = base / "front" / s / "sort.txt"
    check(sha256(file.read_bytes()).hexdigest() == r.sort_sha256, "Changed tracks")
    gt = reference(reader, r)
    raw = load_tracks(file)
    owners = {
        (f, k): j
        for f in raw.keys() & gt.keys()
        for j, k in match_frame(gt[f], raw[f], iou_threshold=0.5).items()
    }
    ends = {
        (s, k): (
            int(t[0, 0]),
            int(t[-1, 0]),
            stable_id(owners, t[:5], k),
            stable_id(owners, t[-5:], k),
        )
        for k, t in group_tracks(rows(file)).items()
    }
    idx = supported(ends)
    good, direct = {}, {}
    for i, j in edges:
        a, b = ends[s, i], ends[s, j]
        check(a[1] < b[0], "Return in eligible graph")
        good[i, j] = a[3] is not None and a[3] == b[2]
        direct[i, j] = good[i, j] and not skipped(s, i, j, ends, idx)
    return good, direct


def summarize(tables, node, r, graph, good, direct, identity):
    for stage, costs in graph.items():
        key = dict(node=node, seq=r.seq, stage=stage)
        pred = profile(costs)
        # Same graph. Drop the direct-probability penalty, never alter the gates.
        identity_only = profile({e: identity[e] for e in costs})
        strict = profile({e: int(not good[e]) for e in costs})
        path = profile({e: int(not direct[e]) for e in costs})
        # With only the incoming slot constraint, take the cheapest per event.
        by_event = defaultdict(list)
        for (_, j), w in costs.items():
            by_event[j].append(w)
        incoming = list(accumulate(sorted(map(min, by_event.values())), initial=0))
        relaxed = list(accumulate(sorted(costs.values()), initial=0))
        credit, possible = support(costs)
        tables["graphs"].append(
            dict(
                **key,
                events=r.events,
                edges=len(costs),
                heads=len(by_event),
                good_edges=sum(good[e] for e in costs),
                direct_edges=sum(direct[e] for e in costs),
                good_heads=len({j for i, j in costs if good[i, j]}),
                direct_heads=len({j for i, j in costs if direct[i, j]}),
                high=sum(w <= LIMIT for w in costs.values()),
                credit_ticks=credit,
                surviving=len(possible),
                relaxed_k=capacity(relaxed),
                incoming_k=capacity(incoming),
            )
        )
        for k, (w, b, d) in enumerate(zip(pred, strict, path, strict=True)):
            tables["curves"].append(
                dict(
                    **key,
                    k=k,
                    pred_ticks=w,
                    identity_ticks=identity_only[k],
                    strict_min=b,
                    direct_min=d,
                    incoming_ticks=incoming[k],
                )
            )
        if stage == "frozen":
            for (k, b), w in sorted(cells(possible, good).items()):
                tables["cells"].append(
                    dict(node=node, seq=r.seq, k=k, strict_fail=b, pred_ticks=w)
                )


def build(base):
    from reliability_source import Checked

    out = defaultdict(list)
    for node in (24, 25):
        root = base / f"node{node}"
        public = RESULTS / NAMES[node]
        roster, loss, identity = graphs(root, public)
        graphs_by_seq = {s: layers(x) for s, x in loss.items()}
        fixed = next(
            r for r in read(public / "analysis/summary.csv") if r["method"] == "fixed2"
        )
        target = int(fixed["auto"]) + 1
        # Relax even the one-link-per-event rule. Only aggregate sums are exported.
        costs = sorted(w for v in loss.values() for w in v.values())
        relaxed = list(accumulate(costs, initial=0))
        k = capacity(relaxed)
        out["relaxation"].append(
            dict(
                node=node,
                edges=len(costs),
                k=k,
                at_k=relaxed[k],
                next_k=relaxed[k + 1],
                target=target,
                at_target=relaxed[target],
            )
        )
        videos = {s: r.frames for s, r in roster.items()}
        with Checked(
            root, manifest_path=public / "members.csv", videos=videos
        ) as reader:
            for s, r in sorted(roster.items()):
                good, direct = endpoint_labels(root, r, reader, loss[s])
                summarize(out, node, r, graphs_by_seq[s], good, direct, identity[s])
    return out


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument(
        "--base", type=Path, required=True, help="Parent of node24 and node25"
    )
    p.add_argument("--out", type=Path, required=True, help="New aggregate directory")
    args = p.parse_args()
    check(not args.out.exists(), "Output already exists")
    write_new(args.out, build(args.base))
