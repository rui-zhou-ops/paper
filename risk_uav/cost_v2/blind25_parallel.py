"""Local, post-collection extension for node 25B. No voting or replacement of labels."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from blind25 import LETTERS, PRIVATE, check, encode, sha
from blind25_check import compare, identity, tally, unique
from blind25_intake import intake

PARTS = (
    "all",
    "priority",
    "lacked_strict",
    "open",
    "skip",
    "missed",
    "conflict",
    "coverage",
)
DIRECT = tuple(LETTERS)
BINARY = {"same", "different"}
PAIR = ("R1", "R2")
REPEAT = "R3"
EXPECTED = dict(R1="independent", R2="independent", R3="repeat")


def select(key, part):
    if part == "all":
        return True
    if part == "priority":
        return key["reason"] != "coverage"
    if part == "lacked_strict":
        return key["unknown"]
    return key["reason"] == part


def decision(row):
    return row["decision"] or "target_" + row["target"]


def person(tasks, keys, rows):
    detail = []
    for t, k, r in zip(tasks, keys, rows, strict=True):
        d = compare(t, k, r)
        d["new_decision"] = decision(r)
        d["candidate_shift"] = any(
            a in {"different_shift", "same_shift"} for a in r["labels"]
        )
        d["alternative_recognized"] = any(
            r["labels"][LETTERS.index(a)] in {"same", "same_shift"} for a in k["direct"]
        )
        d["candidate_shift_count"] = sum(
            a in {"different_shift", "same_shift"} for a in r["labels"]
        )
        d["old_pick_marked_shift"] = k["chosen"] is not None and r["labels"][
            LETTERS.index(k["chosen"])
        ] in {"same_shift", "different_shift"}
        detail.append(d)
    summary = {}
    for part in PARTS:
        sub = [d for k, d in zip(keys, detail, strict=True) if select(k, part)]
        s = tally(sub)
        s.update(
            target_counts=dict(Counter(d["target"] for d in sub)),
            candidate_shift_groups=sum(d["candidate_shift"] for d in sub),
            candidate_shift_count=sum(d["candidate_shift_count"] for d in sub),
            old_pick_shift_count=sum(d["old_pick_marked_shift"] for d in sub),
            flags=dict(Counter(flag for d in sub for flag in d["flags"])),
            no_old_pick=[d["new_decision"] for d in sub if d["old_pick"] is None],
            named_on_old_pick_same_direct=sum(
                d["choice_comparison"] == "same_pick" and d["old_pick_middle"] != "none"
                for d in sub
            ),
            strict_alternative_seen=sum(
                d["alternative_recognized"] for d in sub if d["stratum"] == "missed"
            ),
            same_pick_and_conflict=sum(
                d["choice_comparison"] == "same_pick" and bool(d["review_notes"])
                for d in sub
            ),
        )
        check(
            sum(s["decisions"].values())
            == sum(s["old_identity"].values())
            == sum(s["old_middle"].values())
            == s["picks"],
            "Missing decision",
        )
        check(
            sum(s["old_middle"].get(x, 0) for x in ("none", "present", "uncertain"))
            == s["old_identity"].get("same", 0),
            "Middle denominator mismatch",
        )
        check(s.pop("named_on_old_pick_same_direct") == 0, "Invalid direct pick")
        summary[part] = s
    check(
        [summary[p]["groups"] for p in PARTS] == [36, 13, 31, 6, 3, 2, 2, 23], "Groups"
    )
    check(
        [summary[p]["picks"] for p in PARTS] == [35, 12, 31, 5, 3, 2, 2, 23],
        "Original picks",
    )
    check(
        [summary[p]["candidates"] for p in ("all", "priority", "coverage")]
        == [92, 32, 60],
        "Candidates",
    )
    return detail, summary


def agreement(keys, first, second, part):
    """Agreement on the same item. Never treat shared abstention as a direct link."""
    choices = Counter()
    supports = Counter()
    relations = Counter()
    old_relations = Counter()
    same_id_support = Counter()
    first_vs_second = Counter()
    for k, *rows in zip(keys, first, second, strict=True):
        if not select(k, part):
            continue
        answers = {decision(r) for r in rows}
        if len(answers) > 1:
            outcome = "split"
        elif next(iter(answers)) in DIRECT:
            outcome = "same_direct"
        else:
            outcome = next(iter(answers))
        choices[outcome] += 1
        if len(answers) > 1:
            first_vs_second[
                (
                    "two_different_links"
                    if answers <= set(DIRECT)
                    else (
                        "one_link" if answers.intersection(DIRECT) else "neither_link"
                    )
                )
            ] += 1
        if k["chosen"] is not None:
            n = sum(decision(r) == k["chosen"] for r in rows)
            supports[n] += 1
            j = LETTERS.index(k["chosen"])
            labels = {identity(r["labels"][j]) for r in rows}
            old_relations[next(iter(labels)) if len(labels) == 1 else "split"] += 1
            if labels == {"same"}:
                same_id_support[n] += 1
        for labels in zip(*(r["labels"] for r in rows), strict=True):
            values = set(map(identity, labels))
            kind = (
                "not_binary"
                if not values <= BINARY
                else ("agree" if len(values) == 1 else "disagree")
            )
            relations[kind] += 1
    check(sum(first_vs_second.values()) == choices["split"], "Decision split totals")
    check(same_id_support[2] == supports[2], "Same choice without identity support")
    return dict(
        decisions=dict(choices),
        splits=dict(first_vs_second),
        support_histogram=dict(supports),
        both_same_identity_histogram=dict(same_id_support),
        old_identity=dict(old_relations),
        candidate_identity=dict(relations),
    )


def check_roles(info):
    # Descriptive local analysis at the organizer's request only.
    # This does not grant consent, certify blinding, or authorize publication.
    check(
        info["roles"] == EXPECTED,
        "Expected two independent returns and one original reviewer repeat",
    )
    check(
        info["deviations_recorded"] is True
        and info["organizer_confirmed_roles"] is True
        and info["local_comparison_requested"] is True,
        "Record provenance and analysis scope first",
    )
    check(
        info["preassigned_primary"] in (*PAIR, None, "unconfirmed"), "Invalid primary"
    )
    check(
        info["blinding_report"] in ("confirmed", "unconfirmed", "exception"),
        "Record blinding status",
    )
    check(
        info["consent_and_permissions"] in ("confirmed", "unconfirmed", "local_only"),
        "Record permission status",
    )


def analyze(tasks, keys, exports):
    detail = {}
    summaries = {}
    for r in (*PAIR, REPEAT):
        detail[r], summaries[r] = person(tasks, keys, exports[r])
    pair = {}
    for part in PARTS:
        a = agreement(keys, exports[PAIR[0]], exports[PAIR[1]], part)
        base = summaries[PAIR[0]][part]
        check(
            sum(a["decisions"].values()) == base["groups"]
            and sum(a["support_histogram"].values()) == base["picks"]
            and sum(a["candidate_identity"].values()) == base["candidates"],
            "Incompatible denominators",
        )
        check(
            sum(i * n for i, n in a["support_histogram"].items())
            == sum(summaries[r][part]["decisions"].get("same_pick", 0) for r in PAIR),
            "Paired count mismatch",
        )
        pair[part] = a
    referrals = []
    for i, key in enumerate(keys):
        by_person = {r: detail[r][i]["flags"] for r in PAIR}
        reasons = sorted(set(flag for flags in by_person.values() for flag in flags))
        if reasons:
            referrals.append(
                dict(
                    index=i + 1,
                    code=key["code"],
                    stratum=key["reason"],
                    flags=by_person,
                    independent_flags=reasons,
                )
            )
    repeat_refs = [i + 1 for i, d in enumerate(detail[REPEAT]) if d["flags"]]
    summary = dict(
        independent={r: summaries[r] for r in PAIR},
        repeat=summaries[REPEAT],
        paired_descriptive=pair,
        independent_referrals=len(referrals),
        independent_flags=dict(
            Counter(f for x in referrals for f in x["independent_flags"])
        ),
        repeat_referrals=len(repeat_refs),
    )
    check(
        sum(r["stratum"] != "coverage" for r in referrals) == 13,
        "Missing priority referral",
    )
    return dict(
        detail=detail,
        summary=summary,
        referrals=referrals,
        repeat_referrals=repeat_refs,
    )


def run(pack, verify):
    pack = pack.resolve()
    admin = pack / "admin"
    check(
        pack.is_relative_to(PRIVATE.resolve()) and admin.resolve() == admin,
        "Private folder required",
    )
    path = admin / "intake-01-roles.json"
    receipt = pack / "answers/intake-01/receipt.json"
    check(
        path.is_file() and path.resolve() == path,
        "Confirm provenance in a separate local record first",
    )
    raw = path.read_bytes()
    info = json.loads(raw, object_pairs_hook=unique)
    check_roles(info)
    check(info["receipt_sha256"] == sha(receipt.read_bytes()), "Different intake")
    tasks, keys, exports = intake(pack)
    outputs = analyze(tasks, keys, exports)
    outputs["summary"].update(
        role_record_sha256=sha(raw),
        roles=info["roles"],
        preassigned_primary=info["preassigned_primary"],
        blinding=info["blinding_report"],
        permissions=info["consent_and_permissions"],
    )
    out = admin / "intake-01-comparison"
    check(out.resolve() == out, "Unexpected output path")
    if not verify:
        out.mkdir(exist_ok=False)
    for name, data in outputs.items():
        dest = out / (name + ".json")
        payload = encode(data) + b"\n"
        if verify:
            check(dest.read_bytes() == payload, "Changed private output")
        else:
            with dest.open("xb") as f:
                f.write(payload)
    print("Local descriptive review only. No adjudication or historical edits.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    run(args.pack, args.verify)
