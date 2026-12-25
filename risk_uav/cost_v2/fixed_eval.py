"""Read Polytrack vehicle references only after the historical choices have been sealed."""

from collections import defaultdict, Counter
import json
import sqlite3
from zipfile import ZipFile
from fixed_pilot import BASE, DATA, HERE, source, sha
from unify_eval import (
    load_tracks,
    group_tracks,
    rows,
    match_frame,
    stable_id,
    replay,
    supported,
    skipped,
    PAIR,
    EVENT,
    require,
    np,
    pd,
)
from paths_freeze import locked


def read():
    meta = json.loads((BASE / "sealed.json").read_text())
    require(set(meta) == {"locked", "pred", "evidence"}, "Incomplete receipt")
    require(
        (BASE / "plan.sha256").read_text() == sha(HERE / "FIXED_PILOT_PLAN.md"),
        "Design",
    )
    out = {}
    for d, h in meta.items():
        folder = BASE / d
        require(sha(folder / "lock.json") == h, "Changed decisions")
        out[d] = locked(folder, folder)
    for r in out["locked"]["roster"].itertuples():
        for key in ("sort", "byte", "detections"):
            require(
                sha(BASE / "front" / r.seq / (key + ".txt"))
                == getattr(r, key + "_sha256"),
                "Source",
            )
    return out["locked"], out["pred"]


def reference(r, offset=0):
    s = r.seq.removeprefix("fix_")
    a, b, _, w, h = DATA[s]
    gt = defaultdict(dict)
    with ZipFile(source(s + "_annotations.zip")) as z:
        db = sqlite3.connect(":memory:")
        db.deserialize(z.read(f"{s}_annotations/{s}_gt_cars.sqlite"))
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        for k, f, x, y, u, v in db.execute(
            "SELECT * FROM bounding_boxes ORDER BY frame_number, object_id"
        ):
            require(a <= f <= b and u > x and v > y, "Invalid annotation")
            t = f - a + 1 + offset
            if 1 <= t <= r.frames:
                gt[t][k] = (x * r.width / w, y * 540 / h, u * r.width / w, v * 540 / h)
        db.close()
    return gt


def decisions(t, p):
    x = (
        t["automatic"]
        .query("method in ['fixed2','score']")[PAIR + ["method"]]
        .assign(p=np.nan)
    )
    y = p["choices"].query("method in ['net','count']")[PAIR + ["method", "p"]]
    d = pd.concat([x, y], ignore_index=True)
    require(not d.duplicated(["method", *EVENT]).any(), "Duplicate event")
    require(not d.duplicated(["method", "seq", "old"]).any(), "Duplicate slot")
    return d


def roots(tracks, d):
    prev = {r.new: r.old for r in d.itertuples()}
    out = {}
    for k in tracks:
        z = k
        while z in prev:
            require(tracks[prev[z]][-1, 0] < tracks[z][0, 0], "Overlapping times")
            z = prev[z]
        out[k] = z
    return out


def evaluate(r, p, d, off):
    seq = r.seq
    gt = reference(r, off)
    path = BASE / "front" / seq / "sort.txt"
    raw = load_tracks(path)
    tr = group_tracks(rows(path))
    owners = {
        (f, k): g
        for f in sorted(raw.keys() & gt.keys())
        for g, k in match_frame(gt[f], raw[f], iou_threshold=0.5).items()
    }
    ends = {
        (seq, k): (
            int(z[0, 0]),
            int(z[-1, 0]),
            stable_id(owners, z[:5], k),
            stable_id(owners, z[-5:], k),
        )
        for k, z in tr.items()
    }
    idx = supported(ends)
    y, counts = replay(tr, owners, r.frames, 30)
    require(counts["events"] == r.events, "Denominator")
    y = y[y.delay.eq(2)].assign(seq=seq)[PAIR + ["audit"]].copy()
    y["skip"] = [
        q.audit == "correct" and skipped(seq, q.old, q.new, ends, idx)
        for q in y.itertuples()
    ]
    v = p["probs"].query("seq==@seq").merge(y, on=PAIR, validate="one_to_one")
    require(len(v) == len(y) == (p["probs"].seq == seq).sum(), "Graph")
    a = d[d.seq == seq].merge(y, on=PAIR, validate="many_to_one")
    require(len(a) == (d.seq == seq).sum(), "Lost choices")
    summary = []
    for name in ["fixed2", "score", "count", "net"]:
        q = a[a.method == name]
        k = len(q)
        failed = int(q.audit.ne("correct").sum())
        loss = 1 - q.p.mean() if k and name in ("net", "count") else None
        require(loss is None or loss <= 0.1000001, "Predicted budget exceeded")
        summary.append(
            dict(
                seq=seq,
                offset=off,
                method=name,
                events=r.events,
                auto=k,
                manual=r.events - k,
                failed=failed,
                unknown=int(q.audit.eq("unknown").sum()),
                wrong=int(q.audit.eq("wrong").sum()),
                returns=int(q.audit.eq("returns").sum()),
                skip=int(q.skip.sum()),
                direct=int(k - failed - q.skip.sum()),
                risk=failed / k if k else None,
                predicted_loss=loss,
                passes=(
                    k > 0 and 10 * failed <= k and k > (a.method == "fixed2").sum()
                ),
            )
        )
    ids = {k for group in gt.values() for k in group}
    grouped = defaultdict(list)
    for (f, k), g in owners.items():
        grouped[g].append((f, k))
    link = roots(tr, a[a.method == "net"])
    sizes = Counter(k for group in gt.values() for k in group)
    row = dict(
        seq=seq,
        offset=off,
        frames=r.frames,
        tracks=len(tr),
        gt_cars=len(ids),
        gt_boxes=sum(sizes.values()),
        roi_boxes=sum(map(len, raw.values())),
        matched=len(owners),
        cars_seen=len(grouped),
        events=r.events,
        candidates=len(v),
        eligible=int(v.eligible.sum()),
        eligible_events=len(v[v.eligible].drop_duplicates(EVENT)),
        direct_events=len(
            v[v.eligible & v.audit.eq("correct") & ~v.skip].drop_duplicates(EVENT)
        ),
        max_scene=p["calibrated"].query("seq==@seq").scene.max(),
    )
    for name, transform in [("sort", {k: k for k in tr}), ("net", link)]:
        per_car = [Counter(transform[k] for _, k in grouped[g]) for g in sorted(ids)]
        row[name + "_majority_hits"] = sum(max(c.values(), default=0) for c in per_car)
        row[name + "_one_id_80"] = sum(
            5 * max(c.values(), default=0) >= 4 * sizes[g]
            for g, c in zip(sorted(ids), per_car)
        )
        row[name + "_mixed"] = sum(
            sum(k in c for c in per_car) > 1 for k in set(transform.values())
        )
    return row, summary


def main():
    t, p = read()
    d = decisions(t, p)
    coverage, summary = [], []
    for r in t["roster"].itertuples():
        for off in (0, -1, 1):
            u, z = evaluate(r, p, d, off)
            coverage.append(u)
            summary.extend(z)
    for name, rows0 in (("coverage", coverage), ("comparison", summary)):
        df = pd.DataFrame(rows0)
        print(df.to_string(index=False))
        df.to_csv(
            BASE / (name + ".csv"),
            index=False,
            mode="x",
            lineterminator="\n",
            float_format="%.12g",
        )


if __name__ == "__main__":
    main()
