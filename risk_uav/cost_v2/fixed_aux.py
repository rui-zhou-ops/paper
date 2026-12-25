"""Post hoc check of existing ByteTrack boxes on exactly the same reference frames."""

from collections import defaultdict, Counter
from fixed_eval import read, reference, match_frame, load_tracks, BASE, pd, np
from fixed_pilot import DATA, source
import cv2


def check(r):
    s = r.seq.removeprefix("fix_")
    _, _, _, w, h = DATA[s]
    mask = cv2.imdecode(
        np.frombuffer(source(s + "_mask.png").read_bytes(), np.uint8), 0
    )
    ref = reference(r)
    sizes = Counter(k for objects in ref.values() for k in objects)
    for name in ("sort", "byte"):
        boxes = load_tracks(BASE / "front" / r.seq / (name + ".txt"))
        hits = defaultdict(Counter)
        counts = Counter()
        for t, group in boxes.items():
            keep = {}
            for i, (x, y, u, v) in group.items():
                a, b = (x + u) * w / (2 * r.width), (y + v) * h / 1080
                if 0 <= a < w and 0 <= b < h and mask[int(b), int(a)] >= 128:
                    keep[i] = (x, y, u, v)
                    counts[i] += 1
            for g, k in match_frame(ref.get(t, {}), keep, iou_threshold=0.5).items():
                hits[g][k] += 1
        yield dict(
            seq=r.seq,
            tracker=name,
            boxes=sum(counts.values()),
            tracks=len(counts),
            matched=sum(sum(c.values()) for c in hits.values()),
            seen=len(hits),
            majority_hits=sum(max(c.values()) for c in hits.values()),
            one_id_80=sum(5 * max(c.values()) >= 4 * sizes[g] for g, c in hits.items()),
            mixed=sum(sum(k in c for c in hits.values()) > 1 for k in counts),
        )


if __name__ == "__main__":
    t, _ = read()
    table = pd.DataFrame([z for r in t["roster"].itertuples() for z in check(r)])
    print(table.to_string(index=False))
    table.to_csv(BASE / "trackers.csv", index=False, mode="x", lineterminator="\n")
