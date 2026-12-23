"""Two sequential single decisions in each arm. Only a vehicle answer can carry over."""

from pathlib import Path
from argparse import ArgumentParser
import json
from reliability_tasks import read_trial, frozen, PUBLIC, require
from unify_review import payload as render
from separation import digest


def tag():
    return "node19-v1-" + digest(PUBLIC / "trial/lock.json")


def payload(base):
    data = render(base, trial_reader=read_trial, frozen_reader=frozen, tagger=tag)
    for r in read_trial(base)["trial"].itertuples():
        task = data["tasks"][r.item - 1]
        require(
            len(task["prior"]) == 1 and r.position == 1 + (r.item - 1) % 2,
            "Incorrect arm",
        )
        if r.position == 2:
            require(
                data["tasks"][r.item - 2]["target"] == task["target"],
                "Changed pictures",
            )
        task.update(second=r.position == 2, reuse=r.position == 2 and r.ui == "reuse")
    return data


def build(base, out):
    data = payload(base)
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    with out.open("x", encoding="utf8", newline="\n") as f:
        f.write(
            template.replace("/*PAYLOAD*/null", json.dumps(data, separators=(",", ":")))
        )
    print(len(data["tasks"]), "pages", len(data["images"]), "images")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    build(a.base, a.out)
