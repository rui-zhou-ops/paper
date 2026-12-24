"""Validate one completed independent export and write private comparison tables.
No answers are generated, corrected, imputed, or written back to node 25.
"""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from blind25 import LETTERS, PRIVATE, PUBLIC, SCHEMA, check, encode, middle_names, sha

CAR = {"vehicle", "shift"}
SAME = {"same", "same_shift"}
DIFF = {"different", "different_shift"}
UNSURE = {"uncertain", "other"}
CHOICES = {"uncertain", "none"}


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate JSON field")
    return obj


def sealed(folder):
    """Compare with the published commitments, without reopening old answer files."""
    check(folder.resolve().is_relative_to(PRIVATE.resolve()), "Expected a private pack")
    lock = json.loads((PUBLIC / "lock.json").read_bytes())
    page = (folder / "review/index.html").read_bytes()
    key = (folder / "admin/crosswalk.json").read_bytes()
    check(
        sha(page) == lock["page_sha256"] and sha(key) == lock["crosswalk_sha256"],
        "Different task or crosswalk",
    )
    media = folder / "review/media"
    names = {f.stem: sha(f.read_bytes()) for f in media.glob("*.jpg")}
    check(sha(encode(names)) == lock["media_sha256"], "Missing or changed media")
    packet = json.JSONDecoder().raw_decode(page.decode().split("const pack=", 1)[1])[0]
    private = json.loads(key)
    check(
        packet["token"] == private["token"] and packet["schema"] == SCHEMA,
        "Incompatible materials",
    )
    tasks, keys = packet["items"], private["items"]
    check(
        len(tasks) == len(keys) == 36
        and all(t["code"] == k["code"] for t, k in zip(tasks, keys, strict=True)),
        "Mismatch",
    )
    return packet, keys


def display_check(seen, start, end):
    check(
        type(seen) is list
        and all(type(f) is int for f in seen)
        and sorted(seen) == list(range(start, end)),
        "Incomplete frame display",
    )


def decision_check(decision, possible):
    check(
        type(decision) is str and decision in CHOICES | possible,
        "Incompatible direct choice",
    )


def validate_item(task, row):
    check(
        type(row) is dict
        and set(row) == {"code", "target", "labels", "middle", "decision", "seen"}
        and row["code"] == task["code"],
        "Item identity/fields",
    )
    target, decision = row["target"], row["decision"]
    check(type(target) is str and target in CAR | UNSURE, "Missing target")
    n = len(task["options"])
    check(
        all(
            type(row[k]) is list and len(row[k]) == n
            for k in ("labels", "middle", "seen")
        ),
        "Candidate count",
    )
    possible = set()
    for j, option in enumerate(task["options"]):
        display_check(row["seen"][j], option[0][0], len(task["frames"]))
        label, mid = row["labels"][j], row["middle"][j]
        if target not in CAR:
            check(label is None and mid is None, "Identity on unassessable target")
            continue
        check(type(label) is str and label in SAME | DIFF | UNSURE, "Missing relation")
        if label in SAME:
            check(
                type(mid) is str and mid in CHOICES | set(middle_names(task, j)),
                "Unreported or ineligible intermediate",
            )
            if mid == "none":
                possible.add(LETTERS[j])
        else:
            check(mid is None, "Unexpected intermediate")
    if target in CAR:
        decision_check(decision, possible)
    else:
        check(decision is None, "Unexpected decision")


def validate(packet, raw):
    answer = json.loads(raw, object_pairs_hook=unique)
    check(
        type(answer) is dict
        and set(answer) == {"schema", "token", "rows"}
        and answer["schema"] == SCHEMA
        and answer["token"] == packet["token"],
        "Wrong export",
    )
    rows = answer["rows"]
    check(
        type(rows) is list and len(rows) == len(packet["items"]) == 36,
        "Incomplete export",
    )
    for i, (task, row) in enumerate(zip(packet["items"], rows, strict=True), 1):
        try:
            validate_item(task, row)
        except ValueError as e:
            raise ValueError(f"Item {i}: {e}") from None
    return rows


def identity(label):
    if label in SAME:
        return "same"
    if label in DIFF:
        return "different"
    return label or "not_assessed"


def compare(task, key, row):
    chosen = key["chosen"]
    decision = row["decision"]
    new = decision if decision in tuple(LETTERS) else None
    labels = row["labels"]
    status = Counter()
    anomalies = []
    for j, (a, b) in enumerate(zip(key["labels"], labels, strict=True)):
        x, y = identity(a), identity(b)
        if x in {"same", "different"} and y in {"same", "different"}:
            status["identity_agree" if x == y else "identity_disagree"] += 1
        else:
            status["not_binary"] += 1
        mid = row["middle"][j]
        if mid in tuple(LETTERS) and labels[LETTERS.index(mid)] not in SAME:
            anomalies.append("named_candidate_without_same")
        if mid == "none" and any(
            name in LETTERS and labels[LETTERS.index(name)] in SAME
            for name in middle_names(task, j)
        ):
            anomalies.append("other_same_inside_interval")
    old_index = LETTERS.index(chosen) if chosen else None
    if chosen is None:
        outcome = "no_old_pick"
        relation = "not_applicable"
        middle = None
    else:
        relation = identity(labels[old_index])
        middle = row["middle"][old_index]
        if row["target"] not in CAR:
            relation = "target_" + row["target"]
        if new == chosen:
            outcome = "same_pick"
        elif new:
            outcome = "another_pick"
        elif decision == "none":
            outcome = "none"
        elif decision == "uncertain":
            outcome = "uncertain"
        else:
            outcome = relation
    offset = row["target"] == "shift" or any(
        x in {"same_shift", "different_shift"} for x in labels
    )
    open_question = (
        row["target"] == "uncertain"
        or "uncertain" in labels
        or "uncertain" in row["middle"]
        or decision == "uncertain"
    )
    flags = []
    if offset:
        flags.append("offset")
    if open_question:
        flags.append("uncertain")
    if (
        new != chosen
        or status["identity_disagree"]
        or key["original_target"] != row["target"]
        or key["labels"] != labels
    ):
        flags.append("changed_judgment")
    if key["reason"] != "coverage":
        flags.append("priority_followup")
    if middle and middle not in CHOICES:
        flags.append("intermediate_named")
    if anomalies:
        flags.append("relation_consistency")
    return dict(
        code=task["code"],
        stratum=key["reason"],
        old_pick=chosen,
        lacked_strict=key["unknown"],
        old_pick_identity=relation,
        old_pick_middle=middle,
        choice_comparison=outcome,
        reviewer_choice=decision,
        target=row["target"],
        offset=offset,
        binary_counts=dict(status),
        flags=flags,
        review_notes=sorted(set(anomalies)),
        old_skip_witness_match=(
            (middle in key["witnesses"]) if key["witnesses"] else None
        ),
        chose_strict_alternative=(
            (new in key["direct"]) if key["reason"] == "missed" else None
        ),
    )


def tally(rows):
    original = [r for r in rows if r["old_pick"] is not None]
    counts = Counter()
    for r in rows:
        counts.update(r["binary_counts"])
    return dict(
        groups=len(rows),
        picks=len(original),
        candidates=sum(counts.values()),
        pairwise=dict(counts),
        old_identity=dict(Counter(r["old_pick_identity"] for r in original)),
        decisions=dict(Counter(r["choice_comparison"] for r in original)),
        old_middle=dict(
            Counter(
                (
                    "present"
                    if r["old_pick_middle"] not in (None, "none", "uncertain")
                    else r["old_pick_middle"] or "not_applicable"
                )
                for r in original
            )
        ),
        confirmed_witness_matches=sum(
            r["old_skip_witness_match"] is True for r in rows
        ),
        alternative_selected=sum(r["chose_strict_alternative"] is True for r in rows),
        offset_groups=sum(r["offset"] for r in rows),
        referred_groups=sum(bool(r["flags"]) for r in rows),
    )


def audit(folder, answer):
    packet, keys = sealed(folder)
    check(
        answer.resolve().parent == (folder / "answers").resolve()
        and answer.resolve().is_relative_to(PRIVATE.resolve()),
        "Use this pack's private answers folder",
    )
    raw = answer.read_bytes()
    rows = validate(packet, raw)
    detail = [
        compare(t, k, r) for t, k, r in zip(packet["items"], keys, rows, strict=True)
    ]
    groups = {
        "all": detail,
        "priority": [x for x in detail if x["stratum"] != "coverage"],
        "lacked_strict": [x for x in detail if x["lacked_strict"]],
    }
    for stratum in ("open", "skip", "missed", "conflict", "coverage"):
        groups[stratum] = [x for x in detail if x["stratum"] == stratum]
    summaries = {k: tally(v) for k, v in groups.items()}
    check(
        [summaries[k]["groups"] for k in groups] == [36, 13, 31, 6, 3, 2, 2, 23]
        and summaries["all"]["picks"] == 35
        and summaries["all"]["candidates"] == 92,
        "Denominator drift",
    )
    out = folder / "admin/comparison"
    out.mkdir(exist_ok=False)
    for name, data in (("detail", detail), ("summary", summaries)):
        with (out / (name + ".json")).open("xb") as f:
            f.write(encode(dict(answer_sha256=sha(raw), data=data)) + b"\n")
    print(
        "Complete export validated. Private descriptive comparisons only. No adjudication."
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--answer", type=Path, required=True)
    args = parser.parse_args()
    audit(args.pack, args.answer)
