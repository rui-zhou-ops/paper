"""Offline review page for the frozen eight-camera split. No reference status, prediction or identities embedded."""

from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
import json, base64
from expanded_trial import trial, PUBLIC, require
from expanded_freeze import locked
from unify_overlap import tracks
from separation import digest


def tag(session):
    return f"node25-v1-{session}-" + digest(PUBLIC / "trial/lock.json")


def payload(base, session):
    all_cases = trial(base)
    v = all_cases[all_cases.session == session]
    require(len(v) > 0, "No complete block")
    images = {}
    seqs = {}
    tasks = []
    root = base
    roster = locked(base, "locked")["roster"].set_index("seq")
    for s in v.seq.unique():
        p = root / "front" / s
        r = roster.loc[s]
        require(digest(p / "sort.txt") == r.sort_sha256, "Changed tracks")
        h = sha256()
        for f in range(1, r.frames + 1):
            h.update((root / "frames" / s / f"img{f:06d}.jpg").read_bytes())
        require(h.hexdigest() == r.frames_sha256, "Changed frames")
        seqs[s] = (root, tracks(p)[0], r.frames)

    for k, d in v.groupby("group"):
        r = d.iloc[0]
        root, by, n = seqs[r.seq]

        def image(f):
            key = (r.seq, f)
            if key not in images:
                raw = (root / "frames" / r.seq / f"img{f:06d}.jpg").read_bytes()
                images[key] = (len(images), base64.b64encode(raw).decode("ascii"))
            return images[key][0]

        def strip(k, head):
            fs = sorted(sorted(by[k], reverse=not head)[:5])
            return [[image(f), int(f), *by[k][f].round(4).tolist()] for f in fs]

        target = strip(r.target, True)
        prior = [strip(j, False) for j in d.other]
        f = target[0][1]
        require(
            max(u[-1][1] for u in prior) < f and k == len(tasks) + 1, "Wrong direction"
        )
        require([u[-1][1] for u in prior] == d["last"].tolist(), "End mismatch")
        tasks.append(
            dict(
                target=target,
                prior=prior,
                order=(d.sort_values("card").position - 1).tolist(),
                qa=int(r.qa),
                selective=r.arm.endswith("_stop"),
                batch=r.check == "batch",
                context=[
                    [image(u), int(u), *target[0][2:]]
                    for u in (f - 2, f - 1, f + 1, f + 2)
                    if 1 <= u <= n and u not in by[r.target]
                ],
            )
        )
    return dict(
        tag=tag(session),
        session=session,
        sessions=int(all_cases.session.max()),
        tasks=tasks,
        images=[v[1] for v in images.values()],
    )


def build(base, out, session):
    data = payload(base, session)
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    require(template.count("/*PAYLOAD*/null") == 1, "Missing template")
    with out.open("x", encoding="utf8", newline="\n") as f:
        f.write(
            template.replace("/*PAYLOAD*/null", json.dumps(data, separators=(",", ":")))
        )
    print(len(data["tasks"]), "events", len(data["images"]), "images")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    for s in range(1, 1 + int(trial(a.base).session.max())):
        build(a.base, a.out / f"node25-review-{s}.html", s)
