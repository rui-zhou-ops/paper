"""Post hoc image coverage, disjoint size bands in working pixels. No new prediction."""

import cv2
from fixed_eval import read, reference, BASE, load_tracks, rows, match_frame, np, pd
from fixed_pilot import source, DATA
from collections import defaultdict


def collect(r):
    folder = BASE / "front" / r.seq
    seq = r.seq.removeprefix("fix_")
    _, _, _, w, h = DATA[seq]
    mask = cv2.imdecode(
        np.frombuffer(source(seq + "_mask.png").read_bytes(), np.uint8), 0
    )
    boxes = defaultdict(dict)
    strong = defaultdict(dict)
    for i, (f, _, box, q) in enumerate(rows(folder / "detections.txt")):
        boxes[f][i] = box
        if q[0] >= 0.30:
            strong[f][i] = box
    streams = {
        "det10": boxes,
        "det30": strong,
        "full": load_tracks(folder / "sort_full.txt"),
        "roi": load_tracks(folder / "sort.txt"),
    }
    samples = []
    for f, gt in reference(r).items():
        hits = {
            m: match_frame(gt, tr.get(f, {}), iou_threshold=0.5)
            for m, tr in streams.items()
        }
        for k, (x, y, u, v) in gt.items():
            i, j = int((x + u) * w / (2 * r.width)), int((y + v) * h / 1080)
            samples.append(
                dict(
                    side=np.sqrt((u - x) * (v - y)),
                    inside=int(mask[j, i] >= 128),
                    **{m: int(k in hit) for m, hit in hits.items()}
                )
            )
    z = pd.DataFrame(samples)
    for band, d in [
        ("all", z),
        ("under20", z[z.side < 20]),
        ("20to40", z[(z.side >= 20) & (z.side < 40)]),
        ("40plus", z[z.side >= 40]),
    ]:
        yield dict(
            seq=r.seq,
            band=band,
            n=len(d),
            median_side=d.side.median(),
            **{m: int(d[m].sum()) for m in ["inside", *streams]}
        )


if __name__ == "__main__":
    t, p = read()
    tab = pd.DataFrame([a for r in t["roster"].itertuples() for a in collect(r)])
    print(tab.to_string(index=False))
    tab.to_csv(
        BASE / "diagnosis.csv",
        index=False,
        mode="x",
        lineterminator="\n",
        float_format="%.12g",
    )
