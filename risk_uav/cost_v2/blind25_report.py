"""25B private follow-up tables and a fixed-column, aggregate-only export."""

from argparse import ArgumentParser
from collections import Counter
import csv
import io
import json
from pathlib import Path

from blind25 import LETTERS, PUBLIC, check, middle_names
from blind25_check import SAME, unique
from blind25_intake import intake
from blind25_parallel import PAIR, REPEAT, run

SECTIONS = ("all", "priority", "coverage", "lacked_strict")
STRATA = {
    "open": "框偏",
    "skip": "跳段",
    "missed": "遗漏",
    "conflict": "补证冲突",
    "coverage": "其余待补证",
}
FLAGS = {
    "priority_followup": "优先",
    "changed_judgment": "判断变化",
    "uncertain": "未决",
    "offset": "框偏",
    "intermediate_named": "指出中间段",
    "relation_consistency": "内部关系待查",
}
TERM = {
    "none": "无合适",
    "uncertain": "证据不足",
    "target_other": "非车",
    "target_uncertain": "目标未定",
    "same": "同车",
    "different": "异车",
    "not_applicable": "不适用",
    "other": "候选非车",
}
COUNTS = (
    "same_pick",
    "another_pick",
    "none",
    "uncertain",
    "target_other",
    "target_uncertain",
)


def read(path):
    check(path.is_file() and path.resolve() == path, "Expected a regular local record")
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def clearance(note):
    check(
        note["allow_aggregate_release"] is True
        and note["organizer_reports_consent_access_and_applicable_review"] is True
        and note["organizer_reports_blind_to_previous_judgments"] is True
        and note["organizer_reports_operational_instructions_only"] is True
        and note["preassigned_primary"] is None
        and note["chat_transfer"] == "answers_only",
        "Check scope, blinding and deviations before preparing aggregates",
    )


def aggregate(summary):
    """Never export instance codes, per-item judgments, labels for a single case, or digests."""
    stream = io.StringIO(newline="")
    head = [
        "role",
        "subset",
        "groups",
        "old_picks",
        "candidates",
        *COUNTS,
        "old_same",
        "old_different",
        "old_other_or_unassessed",
        "old_middle_named",
        "old_middle_absent",
        "old_middle_uncertain",
        "binary_agree",
        "binary_disagree",
        "not_binary",
        "target_shift_groups",
        "candidate_shift_groups",
        "any_shift_groups",
        "internal_flags",
        "same_pick_in_flagged_group",
        "referred",
    ]
    writer = csv.DictWriter(stream, fieldnames=head, lineterminator="\n")
    writer.writeheader()
    sources = (
        summary["independent"][PAIR[0]],
        summary["independent"][PAIR[1]],
        summary["repeat"],
    )
    for role, personal in zip(
        ("independent_A", "independent_B", "repeat"), sources, strict=True
    ):
        for subset in SECTIONS:
            s = personal[subset]
            direct = s["decisions"]
            rel = s["old_identity"]
            mid = s["old_middle"]
            b = s["pairwise"]
            check(set(direct) <= set(COUNTS), "Unexpected decision")
            cells = dict(
                groups=s["groups"],
                old_picks=s["picks"],
                candidates=s["candidates"],
                **{c: direct.get(c, 0) for c in COUNTS},
                old_same=rel.get("same", 0),
                old_different=rel.get("different", 0),
                old_other_or_unassessed=s["picks"]
                - rel.get("same", 0)
                - rel.get("different", 0),
                old_middle_named=mid.get("present", 0),
                old_middle_absent=mid.get("none", 0),
                old_middle_uncertain=mid.get("uncertain", 0),
                binary_agree=b.get("identity_agree", 0),
                binary_disagree=b.get("identity_disagree", 0),
                not_binary=b.get("not_binary", 0),
                target_shift_groups=s["target_counts"].get("shift", 0),
                candidate_shift_groups=s["candidate_shift_groups"],
                any_shift_groups=s["offset_groups"],
                internal_flags=s["flags"].get("relation_consistency", 0),
                same_pick_in_flagged_group=s["same_pick_and_conflict"],
                referred=s["referred_groups"],
            )
            check(
                all(type(v) is int and 0 <= v <= 92 for v in cells.values()),
                "Only aggregate counts are permitted",
            )
            writer.writerow(dict(role=role, subset=subset, **cells))
    return stream.getvalue().encode("utf-8")


def paired(summary):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "subset",
            "both_old",
            "one_old",
            "neither_old",
            "both_same_vehicle",
            "both_different_vehicle",
            "other_identity",
            "same_direct",
            "both_none",
            "both_uncertain",
            "same_target_stop",
            "split",
            "split_one_direct",
            "split_two_direct",
            "split_no_direct",
            "binary_agree",
            "binary_disagree",
            "not_binary",
        ]
    )
    for part in SECTIONS:
        x = summary["paired_descriptive"][part]
        h = x["support_histogram"]
        rel = x["old_identity"]
        d = x["decisions"]
        split = x["splits"]
        b = x["candidate_identity"]
        cells = [h.get(str(i), 0) for i in (2, 1, 0)] + [
            rel.get("same", 0),
            rel.get("different", 0),
            sum(v for k, v in rel.items() if k not in ("same", "different")),
            d.get("same_direct", 0),
            d.get("none", 0),
            d.get("uncertain", 0),
            d.get("target_uncertain", 0) + d.get("target_other", 0),
            d.get("split", 0),
            split.get("one_link", 0),
            split.get("two_different_links", 0),
            split.get("neither_link", 0),
            b.get("agree", 0),
            b.get("disagree", 0),
            b.get("not_binary", 0),
        ]
        check(
            all(type(v) is int and 0 <= v <= 92 for v in cells), "Invalid paired count"
        )
        writer.writerow([part, *cells])
    return stream.getvalue().encode()


def issues(task, row):
    """Identify intervals with implicit candidate witnesses, for the organizer only."""
    pairs = []
    for j, m in enumerate(row["middle"]):
        if m == "none":
            for name in middle_names(task, j):
                if (
                    name in tuple(LETTERS)
                    and row["labels"][LETTERS.index(name)] in SAME
                ):
                    pairs.append((LETTERS[j], name))
    return pairs


def diagnose(tasks, keys, answers, detail):
    counts = Counter()
    for i, (t, k) in enumerate(zip(tasks, keys, strict=True)):
        a, b = (detail[r][i] for r in PAIR)
        link_a, link_b = (x["choice_comparison"] == "same_pick" for x in (a, b))
        flags = set(a["flags"] + b["flags"])
        if link_a and link_b and flags:
            counts["joint_pick_referred"] += 1
        if link_a != link_b and "relation_consistency" in flags:
            counts["single_support_internal"] += 1
        if (
            "intermediate_named" in a["flags"]
            and a["old_pick_middle"] == b["old_pick_middle"]
        ):
            counts["same_named_" + k["reason"]] += 1
        if k["reason"] == "open" and a["offset"] and b["offset"]:
            counts["original_shift_both"] += 1
        for r in PAIR:
            pairs = issues(t, answers[r][i])
            if pairs:
                counts["containment_groups"] += 1
                if all(y == k["chosen"] for _, y in pairs):
                    counts["containment_of_original"] += 1
                if k["reason"] == "missed" and any(x in k["direct"] for x, _ in pairs):
                    counts["containment_on_strict_alternative"] += 1
    return dict(counts)


def local_table(tasks, keys, answers, detail, people):
    lines = [
        "| 组序 | 来源 | 原选 | 有严格直接支持的候选 | " + " | ".join(people) + " |",
        "|---:|---|---|---|" + "---|" * len(people),
    ]
    for i, (t, k) in enumerate(zip(tasks, keys, strict=True)):
        desc = []
        for r in people:
            d = detail[r][i]
            val = d["new_decision"]
            choice = TERM.get(val, val)
            relation = TERM.get(d["old_pick_identity"], d["old_pick_identity"])
            m = d["old_pick_middle"]
            middle = (
                "，中间段" + ({"none": "未见", "uncertain": "未定"}.get(m, m))
                if m
                else ""
            )
            flags = "、".join(FLAGS[x] for x in d["flags"]) or "无转交标记"
            extra = "".join(
                f"。{x} 至目标之间另有同车 {y}，但 {x} 填未见"
                for x, y in issues(t, answers[r][i])
            )
            desc.append(f"选项 {choice}。原选{relation}{middle}。{flags}{extra}")
        lines.append(
            f"| {i+1} | {STRATA[k['reason']]} | {k['chosen'] or '无'} | {', '.join(k['direct']) or '无'} | "
            + " | ".join(desc)
            + " |"
        )
    return lines


def report(pack, verify, check_public):
    pack = pack.resolve()
    run(pack, True)
    admin = pack / "admin"
    out = admin / "intake-01-comparison"
    note = read(admin / "intake-01-addendum.json")
    s = read(out / "summary.json")
    check(
        note["record_sha256"] == s["role_record_sha256"],
        "Clarification is not for this intake",
    )
    clearance(note)
    tasks, keys, answers = intake(pack)
    d = read(out / "detail.json")
    diag = diagnose(tasks, keys, answers, d)
    lines = [
        "# 节点 25 补充 B 组织者逐组核查表",
        "",
        "仅限本地。题序为本次工作台顺序，字母只在本组有效。各行保留原答，不作裁决。首列候选关系针对原选，框偏标记包括目标及候选。严格直接支持为空时，证据可能不足。",
        "",
        "## 两名独立复核员",
        "",
        f"按两人标记取并集，共 {s['independent_referrals']} 组转交。下表保留全部 36 组作核对。",
        "",
        *local_table(tasks, keys, answers, d, PAIR),
        "",
        "## 原判断者复判",
        "",
        f"单列 {s['repeat_referrals']} 组转交标记。复判不参与上表的统计或裁决。",
        "",
        *local_table(tasks, keys, answers, d, (REPEAT,)),
        "",
    ]
    files = {
        "review.md": "\n".join(lines).encode("utf-8"),
        "diagnostics.json": (
            json.dumps(diag, sort_keys=True, indent=2) + "\n"
        ).encode(),
        "aggregate.csv": aggregate(s),
        "paired.csv": paired(s),
    }
    for name, payload in files.items():
        dest = out / name
        check(dest.resolve() == dest, "Unexpected output link")
        if verify:
            check(dest.read_bytes() == payload, "Changed report")
        else:
            with dest.open("xb") as f:
                f.write(payload)
    if check_public:
        for name in ("aggregate.csv", "paired.csv"):
            check(
                (PUBLIC / name).read_bytes().replace(b"\r\n", b"\n") == files[name],
                "Published counts differ",
            )
    print("Private follow-up and anonymous summary checked. No upload performed.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--check-public", action="store_true")
    args = parser.parse_args()
    report(args.pack, args.verify, args.check_public)
