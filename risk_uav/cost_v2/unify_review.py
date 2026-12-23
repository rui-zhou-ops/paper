"""Build the full-display node 18 trial. No test labels or model outputs in the HTML."""

from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
import base64, json
from unify_trial import read_trial, frozen, PUBLIC, tracks, require
from separation import digest


def tag():
    return "node18-v1-" + digest(PUBLIC / "trial/lock.json")


def payload(base, *, trial_reader=read_trial, frozen_reader=frozen, tagger=tag):
    tasks = []
    images = {}
    table = trial_reader(base)["trial"]
    roster = frozen_reader(base)["roster"].set_index("seq")
    source = {}
    for s in table.seq.unique():
        root = base / "front" / s
        r = roster.loc[s]
        require(r.sort_sha256 == digest(root / "sort.txt"), "Stale tracks")
        h = sha256()
        for f in range(1, r.frames + 1):
            h.update((base / "frames" / s / f"img{f:06d}.jpg").read_bytes())
        require(r.frames_sha256 == h.hexdigest(), "Stale images")
        source[s] = tracks(root)[0]
    for item, d in table.groupby("item"):
        r = d.iloc[0]
        s = r.seq
        anchor = source[s][r.target]
        peers = table[(table.pair == r.pair) & (table.ui == r.ui)]
        require(
            len(peers) == 2 and peers.target.nunique() == 1 and item == 1 + len(tasks),
            "Bad block",
        )

        def strip(boxes, window, critical):
            chosen = set(critical) - {0}
            require(chosen.issubset(set(window)) and len(window) > 0, "Invisible focus")
            for f in (window[0], window[-1], window[len(window) // 2]):
                if len(chosen) < 3:
                    chosen.add(f)
            pics = []
            for f in sorted(chosen):
                if (s, f) not in images:
                    buf = (base / "frames" / s / f"img{f:06d}.jpg").read_bytes()
                    images[s, f] = (len(images), base64.b64encode(buf).decode("ascii"))
                pics.append([images[s, f][0], int(f), *boxes[f].round(5).tolist()])
            return pics

        target = strip(anchor, sorted(anchor)[:5], peers.focus)
        prior = []
        for q in d.sort_values("rank").itertuples():
            other = source[s][q.other]
            win = (
                sorted(other, key=lambda t: (abs(t - q.focus), t))[:5]
                if q.focus
                else [t for t in sorted(other) if t < min(anchor)][-5:]
            )
            prior.append(strip(other, sorted(win), [q.focus]))
        tasks.append(dict(target=target, prior=prior))
    return dict(tag=tagger(), tasks=tasks, images=[z for i, z in images.values()])


def build(base, out):
    data = payload(base)
    template = Path(__file__).with_name("unify_review.html").read_text(encoding="utf8")
    require(template.count("/*PAYLOAD*/null") == 1, "Missing template")
    with out.open("x", encoding="utf8", newline="\n") as f:
        f.write(
            template.replace("/*PAYLOAD*/null", json.dumps(data, separators=(",", ":")))
        )
    print("pages", len(data["tasks"]), "images", len(data["images"]))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    build(a.base, a.out)
