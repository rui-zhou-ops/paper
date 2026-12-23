"""Offline blinded timed review for a sealed node 14 pilot. Raw exports stay local."""

import argparse
import base64
import json
from pathlib import Path
from strata import HERE, PUBLIC, PAIR, np, pd, digest, locked, require
from separation_eval import held_reference
from strata_front import VIDEOS


def tag():
    return json.loads((PUBLIC / "lock.json").read_text())["pilot"]


def version_tag(corrections=False):
    return tag() + ("-conflicts-v2" if corrections else "-time-v2")


def panels(tables, frames, tracks, corrections=False):
    images = {}
    tasks = []
    data = {}
    for r in tables["pilot"].itertuples():
        if corrections and r.role != "C":
            continue
        s = r.seq
        if s not in data:
            f = tracks / s / "sort.txt"
            row = tables["roster"].set_index("seq").loc[s]
            require(digest(f) == row.sort_sha256, "Wrong track input")
            data[s] = np.loadtxt(f, delimiter=",", ndmin=2)
        d = data[s]

        def track(k):
            return d[d[:, 1] == k]

        targets = [track(r.new)]
        if r.role == "C":
            targets.append(track(r.winner))
        if r.swap:
            targets.reverse()
        t = min(x[0, 0] for x in targets)
        old = track(r.old)
        old = old[old[:, 0] < t][-5:]
        require(len(old) > 0, "Missing prior observations")

        def panel(a, end):
            idx = [-1, -3, -5] if end else [0, 2, 4]
            entries = []
            for j in idx:
                if not -len(a) <= j < len(a):
                    continue
                frame = int(a[j, 0])
                key = (s, frame)
                if key not in images:
                    buf = (frames / s / f"img{frame:06d}.jpg").read_bytes()
                    images[key] = (len(images), base64.b64encode(buf).decode("ascii"))
                entries.append([images[key][0], frame, *a[j, 2:6].round(2).tolist()])
            return entries

        tasks.append(
            dict(
                item=r.item,
                staged=not corrections and r.arm == "staged",
                pictures=[panel(old, True)] + [panel(x, False) for x in targets],
                width=int(tables["roster"].set_index("seq").loc[s, "width"]),
            )
        )
    return tasks, [s for _, s in images.values()]


def build(tables, frames, tracks, out, corrections=False):
    tasks, images = panels(tables, frames, tracks, corrections)
    payload = dict(
        tag=version_tag(corrections),
        corrections=corrections,
        items=tasks,
        images=images,
    )
    page = (HERE / "strata_review.html").read_text(encoding="utf8")
    with out.open("x", encoding="utf8", newline="\n") as f:
        f.write(
            page.replace("/*PAYLOAD*/null", json.dumps(payload, separators=(",", ":")))
        )


def validate(obj, trial, *, v2=False):
    require(
        obj.get("tag") == (version_tag() if v2 else tag())
        and len(obj["rows"]) == len(trial),
        "Missing or mismatched pilot",
    )
    times = pd.DataFrame(obj["rows"])
    require(times.item.tolist() == trial.item.tolist(), "Out-of-order or repeated item")
    z = trial.merge(times, on="item", validate="one_to_one")
    require(
        set(times)
        == {
            "item",
            "answer",
            "first",
            "active",
            "wall",
            "reveal",
            "edits",
            "pauses",
            "firstAnswer",
            "revealedAt",
        },
        "Wrong export format",
    )
    for c in ("first", "active", "wall", "edits", "pauses", "revealedAt"):
        require(np.isfinite(z[c]).all() and (z[c] >= 0).all(), "Invalid timing")
    require(
        ((z.active >= z["first"]) & (z["first"] > 0) & (z.wall + 10 >= z.active)).all(),
        "Bad timing order",
    )
    require(
        z.reveal.isin([True, False]).all() and (~z.reveal | (z.arm == "staged")).all(),
        "Invalid expansion",
    )
    require(
        ((z.revealedAt <= z.active) & (z.reveal == (z.revealedAt > 0))).all(),
        "Bad reveal time",
    )
    for c in ("answer", "firstAnswer"):
        require(
            (
                z[c].isin(["A", "none", "uncertain", "invalid"])
                | ((z.role == "C") & z[c].isin(["B", "both"] if v2 else ["B"]))
            ).all(),
            "Invalid answer",
        )
    return z


def validate_corrections(obj, trial):
    """Only explicit new decisions. A skipped item has no new interpretation."""
    require(obj.get("tag") == version_tag(True), "Wrong correction form")
    records = obj.get("rows")
    require(isinstance(records, list) and len(records) > 0, "Empty corrections")
    require(
        all(
            isinstance(r, dict)
            and set(r) == {"item", "answer"}
            and type(r["item"]) is int
            and isinstance(r["answer"], str)
            for r in records
        ),
        "Bad correction fields",
    )
    edits = pd.DataFrame(records)
    require(
        edits.item.is_unique
        and edits.answer.isin(["A", "B", "both", "none", "invalid", "uncertain"]).all(),
        "Invalid or repeated correction",
    )
    subset = trial[trial.role.eq("C")].merge(edits, on="item", validate="one_to_one")
    require(len(subset) == len(edits), "Correction outside conflict trial")
    return subset


def classify(z, labels, *, v2=False):
    require(
        not (z.answer.eq("both") & (~z.role.eq("C") | (not v2))).any(),
        "Invalid dual response",
    )
    # Identity quality is scored only when the whole comparison has clear labels.
    z = z.merge(labels[PAIR + ["audit"]], on=PAIR, validate="one_to_one", how="left")
    rivals = labels[["seq", "old", "new", "audit"]].rename(
        columns={"new": "winner", "audit": "rival"}
    )
    z = z.merge(rivals, on=["seq", "old", "winner"], validate="many_to_one", how="left")
    require(z[["audit", "rival"]].notna().all().all(), "Missing reference")
    conflict = z.role == "C"
    same = z.audit == "correct"
    other = conflict & (z.rival == "correct")
    # Return events cannot supply an unambiguous human identity label.
    known = (
        z.audit.isin(["correct", "wrong"])
        & (~conflict | z.rival.isin(["correct", "wrong"]))
        & (~(same & other) | v2)
    )
    a = np.where(z.swap == 1, other, same)
    b = np.where(z.swap == 1, same, other)
    truth = np.where(a & b, "both", np.where(a, "A", np.where(b, "B", "none")))
    z["unknown"] = ~known
    z["unresolved"] = z.answer.isin(["uncertain", "invalid"])
    z["clear"] = known & ~z.unresolved
    z["wrong"] = z.clear & (z.answer != truth)
    if "active" in z:
        z["post"] = z.active - z["first"]
    return z


def correction_summary(z, labels):
    """Score the selected subset only. This is neither a merge instruction nor a timed arm."""
    d = classify(z, labels, v2=True)
    return pd.DataFrame(
        [
            dict(
                supplemented=len(d),
                both=d.answer.eq("both").sum(),
                only_one=d.answer.isin(["A", "B"]).sum(),
                neither=d.answer.eq("none").sum(),
                unresolved=d.unresolved.sum(),
                reference_unclear=d.unknown.sum(),
                clear_decisions=d.clear.sum(),
                errors=d.wrong.sum(),
            )
        ]
    )


def summarize(z, labels, *, v2=False):
    z = classify(z, labels, v2=v2)
    out = []
    for role in ("C", "L", "H", "all"):
        sub = z if role == "all" else z[z.role == role]
        if not len(sub):
            continue
        pairs = sub.pivot(index="pair", columns="arm", values="active")
        require(
            not pairs.isna().any().any() and set(pairs) == {"staged", "full"},
            "Broken pairs",
        )
        diff = pairs.staged - pairs.full
        for arm, v in sub.groupby("arm"):
            out.append(
                dict(
                    role=role,
                    arm=arm,
                    n=len(v),
                    view_seconds=v.active.sum() / 1000,
                    first_seconds=v["first"].sum() / 1000,
                    after_choice_seconds=v.post.sum() / 1000,
                    wall_seconds=v.wall.sum() / 1000,
                    pauses=v.pauses.sum(),
                    expanded=v.reveal.sum(),
                    edits=v.edits.sum(),
                    unresolved=v.unresolved.sum(),
                    nonvehicle=v.answer.eq("invalid").sum(),
                    no_clear_reference=v.unknown.sum(),
                    clear_decisions=v.clear.sum(),
                    errors=v.wrong.sum(),
                    mean_paired_staged_minus_full_s=diff.mean() / 1000,
                    median_difference_s=diff.median() / 1000,
                )
            )
    return pd.DataFrame(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--conflicts-only",
        action="store_true",
        help="Build or score the separate, untimed correction form",
    )
    for name in ("tracks", "locked", "out", "frames", "answers", "toolkit-zip"):
        p.add_argument(
            "--" + name, type=Path, required=name in ("locked", "out", "tracks")
        )
    a = p.parse_args()
    tables = locked(a.locked)
    if a.answers:
        if not a.toolkit_zip:
            p.error("--answers needs --toolkit-zip")
        obj = json.loads(a.answers.read_text(encoding="utf-8-sig"))
        v2 = obj.get("tag") == version_tag()
        actual = (
            validate_corrections(obj, tables["pilot"])
            if a.conflicts_only
            else validate(obj, tables["pilot"], v2=v2)
        )
        labels = held_reference(tables["roster"], a.tracks, a.toolkit_zip, VIDEOS)
        result = (
            correction_summary(actual, labels)
            if a.conflicts_only
            else summarize(actual, labels, v2=v2)
        )
        result.to_csv(a.out, index=False, mode="x", lineterminator="\n")
    else:
        if not a.frames:
            p.error("Supply --frames for the private page")
        build(tables, a.frames, a.tracks, a.out, a.conflicts_only)
