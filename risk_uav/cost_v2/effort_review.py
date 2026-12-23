"""Offline review, with optional unboxed temporal context for short fragments."""

from argparse import ArgumentParser
from pathlib import Path
import base64, json
from effort_trial import read_trial, frozen, PUBLIC, require
from unify_review import payload as render
from separation import digest


def tag():
    return "node21-v1-" + digest(PUBLIC / "trial/lock.json")


def payload(base):
    data = render(base, trial_reader=read_trial, frozen_reader=frozen, tagger=tag)
    table = read_trial(base)["trial"]
    require(table.ui.eq("pending").all(), "Treatment must not be preassigned")
    lengths = frozen(base)["spans"].set_index(["seq", "track"]).length.to_dict()
    roster = frozen(base)["roster"].set_index("seq")
    extra = {}
    for r in table.itertuples():
        task = data["tasks"][r.item - 1]
        require(
            len(task["prior"]) == 1 and r.position == 1 + (r.item - 1) % 2,
            "Changed position",
        )
        if r.position == 2:
            require(
                data["tasks"][r.item - 2]["target"] == task["target"], "Changed target"
            )
        nearby = []
        if len(task["target"]) <= 2:
            first, last = task["target"][0][1], task["target"][-1][1]
            for f in (first - 2, last + 2):
                if 1 <= f <= roster.loc[r.seq, "frames"]:
                    if (r.seq, f) not in extra:
                        buf = (base / "frames" / r.seq / f"img{f:06d}.jpg").read_bytes()
                        extra[r.seq, f] = len(data["images"])
                        data["images"].append(base64.b64encode(buf).decode("ascii"))
                    nearby.append([extra[r.seq, f], f])
        task.update(
            second=r.position == 2,
            short=bool(lengths[r.seq, r.target] < 5),
            nearby=nearby,
        )
    return data


def build(base, out):
    data = payload(base)
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    require(template.count("/*PAYLOAD*/null") == 1, "Missing template")
    with out.open("x", encoding="utf8", newline="\n") as f:
        f.write(
            template.replace("/*PAYLOAD*/null", json.dumps(data, separators=(",", ":")))
        )
    print(len(data["tasks"]), "pages", len(data["images"]), "images")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    build(a.base, a.out)
