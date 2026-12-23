"""Post-hoc appearance diagnostic on frozen node 15 candidates, never a decision rule."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
import hashlib
import io

from paths_freeze import locked
from paths_front import VIDEOS
from paths_eval import held_reference, write
from strata import pd, np, PAIR, EVENT, require
from sklearn.metrics import roc_auc_score
from PIL import Image


def center_rgb(im, box):
    # Central 60% horizontally and vertically. Keep frames equally weighted.
    x, y, w, h = box
    left, top = np.floor([x + 0.2 * w, y + 0.2 * h]).astype(int).clip(min=0)
    right, bottom = np.ceil([x + 0.8 * w, y + 0.8 * h]).astype(int)
    region = im[top : max(0, bottom), left : max(0, right)]
    if not region.size:
        return None
    return np.median(region.reshape(-1, 3), axis=0)


def descriptors(folder, roster):
    from skimage.color import rgb2lab

    out = {}
    for video in roster.itertuples():
        s = video.seq
        requests = defaultdict(list)
        samples = defaultdict(list)
        tracks = pd.read_csv(folder / "front" / s / "sort.txt", header=None)
        for k, track in tracks.groupby(1):
            a = track.sort_values(0).to_numpy()
            for side, part in (("head", a[:5]), ("tail", a[-5:])):
                for row in part:
                    requests[int(row[0])].append((k, side, row[2:6]))
        h = hashlib.sha256()
        for index in range(1, video.frames + 1):
            buf = (folder / "frames" / s / f"img{index:06d}.jpg").read_bytes()
            h.update(buf)
            if index not in requests:
                continue
            with Image.open(io.BytesIO(buf)) as im:
                pixels = np.asarray(im.convert("RGB"))
            for k, side, box in requests[index]:
                rgb = center_rgb(pixels, box)
                if rgb is not None:
                    samples[k, side].append(rgb)
        require(h.hexdigest() == video.frames_sha256, "Changed frame input")
        keys = list(samples)
        rgb = np.array([np.median(samples[key], axis=0) for key in keys]) / 255
        for (k, side), value in zip(keys, rgb2lab(rgb)):
            out[s, k, side] = value
    return out


def distances(table, desc):
    d = table.copy()
    diff = np.array(
        [
            desc[r.seq, r.old, "tail"] - desc[r.seq, r.new, "head"]
            for r in d.itertuples()
        ]
    )
    d["lightness"] = np.abs(diff[:, 0])
    d["chroma_plane"] = np.linalg.norm(diff[:, 1:], axis=1)
    d["lab"] = np.linalg.norm(diff, axis=1)
    return d


def report(graph, pool):
    out = []
    for name, v in (("all", graph), ("top", pool)):
        for axis in ["lab", "chroma_plane", "lightness"]:
            for seq, part in [("all", v), *v.groupby("seq")]:
                x = part[part.audit.isin(["wrong", "correct"])]
                pos = x[x.audit == "correct"][axis]
                neg = x[x.audit == "wrong"][axis]
                # One diagnostic tail chosen by rank only. Do not optimize a cutoff.
                tail = part.sort_values(
                    [axis, *PAIR], ascending=[False, True, True, True, True]
                ).head(len(part) // 10)
                out.append(
                    dict(
                        pool=name,
                        channel=axis,
                        seq=seq,
                        n=len(part),
                        same=len(pos),
                        different=len(neg),
                        unverified=len(part) - len(x),
                        median_same=pos.median() if len(pos) else None,
                        median_different=neg.median() if len(neg) else None,
                        auc=(
                            roc_auc_score(x.audit == "wrong", x[axis])
                            if len(pos) and len(neg)
                            else None
                        ),
                        tail=len(tail),
                        tail_same=tail.audit.eq("correct").sum(),
                        tail_different=tail.audit.eq("wrong").sum(),
                        tail_unverified=(~tail.audit.isin(["correct", "wrong"])).sum(),
                    )
                )
    return pd.DataFrame(out)


def within_event(graph, pool):
    """One proposal per event, no deduplication across events and no release."""
    oracle = (
        graph.groupby(EVENT)
        .agg(
            candidates=("old", "size"),
            available=("audit", lambda x: (x == "correct").any()),
            different=("audit", lambda x: (x == "wrong").any()),
        )
        .reset_index()
    )
    best = graph.sort_values([*EVENT, "lab", "old"]).drop_duplicates(EVENT)
    d = pool.merge(
        best[PAIR + ["audit"]],
        on=EVENT,
        suffixes=("_base", "_colour"),
        validate="one_to_one",
    ).merge(oracle, on=EVENT, validate="one_to_one")
    require(len(d) == len(pool) == len(oracle), "Event lost")
    rows = []
    for scope, v in [
        ("all", d),
        ("multiple", d[d.candidates > 1]),
        ("with_both_labels", d[d.available & d.different]),
    ]:
        a, b = v.audit_base, v.audit_colour
        rows.append(
            dict(
                scope=scope,
                n=len(v),
                has_confirmed=v.available.sum(),
                changed=(v.old_base != v.old_colour).sum(),
                base_same=a.eq("correct").sum(),
                base_different=a.eq("wrong").sum(),
                base_unclear=(~a.isin(["correct", "wrong"])).sum(),
                colour_same=b.eq("correct").sum(),
                colour_different=b.eq("wrong").sum(),
                colour_unclear=(~b.isin(["correct", "wrong"])).sum(),
                same_gained=(a.ne("correct") & b.eq("correct")).sum(),
                same_lost=(a.eq("correct") & b.ne("correct")).sum(),
            )
        )
    return pd.DataFrame(rows)


def run(root, archive):
    t = locked(root / "locked")
    labels = held_reference(t["roster"], root / "front", archive, VIDEOS)
    desc = descriptors(root, t["roster"])
    graph = distances(labels, desc)
    pool = t["pool"][PAIR].merge(graph, on=PAIR, validate="one_to_one")
    require(
        len(pool) == len(t["pool"]) and len(graph) == len(t["graph"]), "Missing pairs"
    )
    return dict(colour=report(graph, pool), rerank=within_event(graph, pool))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for key in ("root", "toolkit-zip", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    write(run(a.root, a.toolkit_zip), a.out)
