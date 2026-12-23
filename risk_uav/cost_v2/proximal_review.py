"""Offline review page for old footage. No reference status, prediction or identities embedded."""

from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
import json, base64
from proximal_trial import read_trial, view, PUBLIC, require
from unify_overlap import tracks
from separation import digest


def tag():
    return "node22-v1-" + digest(PUBLIC / "trial/lock.json")


def payload(base):
    v = read_trial(base)
    images = {}
    seqs = {}
    tasks = []
    for i, g in v.groupby("node"):
        root = base.parent / f"node{i}"
        roster = view(base, i)["roster"].set_index("seq")
        for s in g.seq.unique():
            p = root / "front" / s
            r = roster.loc[s]
            require(digest(p / "sort.txt") == r.sort_sha256, "Changed tracks")
            h = sha256()
            for f in range(1, r.frames + 1):
                h.update((root / "frames" / s / f"img{f:06d}.jpg").read_bytes())
            require(h.hexdigest() == r.frames_sha256, "Changed frames")
            seqs[s] = (root, tracks(p)[0], r.frames)

    for r in v.itertuples():
        root, by, n = seqs[r.seq]

        def image(f):
            key = (r.seq, f)
            if key not in images:
                raw = (root / "frames" / r.seq / f"img{f:06d}.jpg").read_bytes()
                images[key] = (len(images), base64.b64encode(raw).decode("ascii"))
            return images[key][0]

        def strip(k, head):
            fs = sorted(sorted(by[k], reverse=not head)[:5])
            return [
                [image(f), int(f), *by[k][f].round(4).tolist()]
                for f in sorted({fs[0], fs[len(fs) // 2], fs[-1]})
            ]

        target = strip(r.target, True)
        prior = strip(r.other, False)
        f = target[0][1]
        require(prior[-1][1] < f and r.item == len(tasks) + 1, "Wrong direction")
        context = [
            [image(j), int(j), *target[0][2:]]
            for j in (f - 2, f - 1, f + 1, f + 2)
            if 1 <= j <= n and j not in by[r.target]
        ]
        tasks.append(
            dict(
                target=target,
                prior=[prior],
                nearby=context,
                pos=r.position,
                adaptive=r.arm == "adaptive",
                single=len(by[r.target]) == 1,
            )
        )
    return dict(tag=tag(), tasks=tasks, images=[v[1] for v in images.values()])


def build(base, out):
    data = payload(base)
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    require(template.count("/*PAYLOAD*/null") == 1, "Missing template")
    with out.open("x", encoding="utf8", newline="\n") as f:
        f.write(
            template.replace("/*PAYLOAD*/null", json.dumps(data, separators=(",", ":")))
        )
    print(len(data["tasks"]), "candidate tasks", len(data["images"]), "images")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    build(a.base, a.out)
