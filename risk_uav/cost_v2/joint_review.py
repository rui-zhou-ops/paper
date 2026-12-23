"""Build and verify the node 17 paired review offline. No reference labels in the page."""

from pathlib import Path
from argparse import ArgumentParser
from hashlib import sha256
import base64
import json

from joint_trial import read_trial, inputs, require, np, PUBLIC
from separation import digest


def tag():
    return "node17-v1-" + digest(PUBLIC / "trial/lock.json")


def payload(base):
    trial = read_trial(base)
    tables = inputs(base)
    tracks = {}
    images = {}
    tasks = []
    verified = set()
    for r in trial["trial"].itertuples():
        s = r.seq
        record = tables[r.arm]["roster"].set_index("seq").loc[s]
        path = base / "frames" / s
        if s not in verified:
            h = sha256()
            for f in range(1, record.frames + 1):
                h.update((path / f"img{f:06d}.jpg").read_bytes())
            require(h.hexdigest() == record.frames_sha256, "Changed frames")
            verified.add(s)
        if (r.arm, s) not in tracks:
            txt = (
                (base if r.arm == "primary" else base / r.arm)
                / "front"
                / s
                / "sort.txt"
            )
            require(digest(txt) == record.sort_sha256, "Changed tracks")
            tracks[r.arm, s] = np.loadtxt(txt, delimiter=",")
        obs = tracks[r.arm, s]

        def strip(k, new):
            tr = obs[obs[:, 1] == k]
            rows = tr[:5] if new else tr[tr[:, 0] < r.start][-5:]
            require(len(rows) > 0, "Empty track")
            parts = []
            for j in sorted({0, (len(rows) - 1) // 2, len(rows) - 1}):
                t = int(rows[j, 0])
                if (s, t) not in images:
                    buf = (path / f"img{t:06d}.jpg").read_bytes()
                    images[s, t] = (len(images), base64.b64encode(buf).decode("ascii"))
                parts.append([images[s, t][0], t, *rows[j, 2:6].round(4).tolist()])
            return parts

        opt = trial["options"].query("item==@r.item").sort_values("rank")
        require(len(opt) == r.n and not opt.iloc[0].optional, "Wrong order")
        tasks.append(
            dict(
                target=strip(r.new, True),
                prior=[strip(z.old, False) for z in opt.itertuples()],
                visible=int(r.n - r.folded if r.ui == "fold" else r.n),
            )
        )
    return dict(tag=tag(), tasks=tasks, images=[v for _, v in images.values()])


def build(base, out):
    data = payload(base)
    html = Path(__file__).with_name("joint_review.html").read_text(encoding="utf-8")
    with out.open("x", encoding="utf-8", newline="\n") as f:
        f.write(
            html.replace("/*PAYLOAD*/null", json.dumps(data, separators=(",", ":")))
        )
    print("pages", len(data["tasks"]), "frames", len(data["images"]))


def validate(base, path):
    d = read_trial(base)["trial"]
    obj = json.loads(path.read_text(encoding="utf-8-sig"))
    require(obj.get("tag") == tag() and len(obj["rows"]) == len(d), "Wrong study")
    for r, v in zip(d.itertuples(), obj["rows"], strict=True):
        require(
            v["item"] == r.item
            and v["target"] in ["vehicle", "other", "uncertain"]
            and type(v["opened"]) is bool
            and (r.ui == "fold" or not v["opened"])
            and all(
                type(v[c]) is int and v[c] >= 0
                for c in ["active", "wall", "pauses", "edits"]
            )
            and 0 < v["active"] <= v["wall"]
            and len(v["choices"]) == r.n,
            "Invalid item",
        )
        for i, a in enumerate(v["choices"]):
            hidden = r.ui == "fold" and not v["opened"] and i >= r.n - r.folded
            if v["target"] != "vehicle":
                require(a == "na", "Invalid target cannot have matches")
            elif hidden:
                require(a == "hidden", "Unknown hidden response")
            else:
                require(
                    a in ["same", "different", "other", "uncertain"], "Invalid option"
                )
    return obj["rows"]


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    build(a.base, a.out)
