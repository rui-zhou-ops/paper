"""Create an offline blind endpoint check; score only a matching complete export."""

from pathlib import Path
import argparse
import json
import base64
import hashlib

from attributes_freeze import PUBLIC, locked, pd, np, require
from attributes_eval import write
from separation import digest

ANSWERS = ("vehicle", "other", "uncertain")


def tag():
    return "node16-v1-" + json.loads((PUBLIC / "lock.json").read_text())["pilot"]


def build(root, out):
    tables = locked(root / "locked")
    roster = tables["roster"].set_index("seq")
    trial = tables["pilot"]
    content = []
    images = {}
    data = {}
    for r in trial.itertuples():
        s = r.seq
        folder = root / "frames" / s
        if s not in data:
            path = root / "front" / s / "sort.txt"
            require(digest(path) == roster.loc[s, "sort_sha256"], "Changed input")
            h = hashlib.sha256()
            for j in range(1, int(roster.loc[s, "frames"]) + 1):
                h.update((folder / f"img{j:06d}.jpg").read_bytes())
            require(h.hexdigest() == roster.loc[s, "frames_sha256"], "Frame change")
            data[s] = np.loadtxt(path, delimiter=",", ndmin=2)
        track = data[s][data[s][:, 1] == r.track]
        window = track[:5] if r.side == "head" else track[-5:][::-1]
        pics = []
        for j in sorted({0, (len(window) - 1) // 2, len(window) - 1}):
            f = int(window[j, 0])
            if (s, f) not in images:
                buf = (folder / f"img{f:06d}.jpg").read_bytes()
                images[s, f] = (len(images), base64.b64encode(buf).decode("ascii"))
            pics.append([images[s, f][0], f, *window[j, 2:6].round(3).tolist()])
        content.append(sorted(pics, key=lambda row: row[1]))
    obj = dict(tag=tag(), items=content, images=[v for _, v in images.values()])
    template = (Path(__file__).parent / "attributes_review.html").read_text(
        encoding="utf8"
    )
    with out.open("x", encoding="utf8", newline="\n") as f:
        f.write(
            template.replace("/*PAYLOAD*/null", json.dumps(obj, separators=(",", ":")))
        )
    print("pages", len(content), "frames", len(images))


def validate(obj, pilot):
    require(
        obj.get("tag") == tag()
        and isinstance(obj.get("rows"), list)
        and len(obj["rows"]) == len(pilot) == 24,
        "Missing or mismatched answers",
    )
    for r, item in zip(obj["rows"], pilot.item):
        require(
            isinstance(r, dict)
            and set(r) == {"item", "answer", "active", "wall", "edits", "pauses"}
            and r["answer"] in ANSWERS
            and r["item"] == item
            and all(
                type(r[k]) is int and r[k] >= 0
                for k in ("item", "active", "wall", "edits", "pauses")
            )
            and 0 < r["active"] <= r["wall"],
            "Invalid answer or timing",
        )
    return pilot.merge(pd.DataFrame(obj["rows"]), on="item", validate="one_to_one")


def summarize(tables, obj):
    v = validate(obj, tables["pilot"])
    counts = tables["endpoints"].groupby(["seq", "weak"]).size()
    strata = []
    for k, z in v.groupby(["seq", "weak"]):
        require(len(z) == min(4, counts[k]), "Stratum mismatch")
        strata.append(
            dict(
                weak=k[1],
                population=counts[k],
                n=len(z),
                **{a: z.answer.eq(a).sum() for a in ANSWERS},
                active_s=z.active.sum() / 1000,
                wall_s=z.wall.sum() / 1000,
                pauses=z.pauses.sum(),
            )
        )
    d = pd.DataFrame(strata)
    for a in ANSWERS:
        d[a + "_expanded"] = d[a] * d.population / d.n
    agg = d.groupby("weak").sum().reset_index()
    for a in ANSWERS:
        agg[a + "_weighted_share"] = agg[a + "_expanded"] / agg.population
    return agg


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--answers", type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    if a.answers:
        obj = json.loads(a.answers.read_text(encoding="utf-8-sig"))
        write(dict(validation=summarize(locked(a.root / "locked"), obj)), a.out)
    else:
        build(a.root, a.out)
