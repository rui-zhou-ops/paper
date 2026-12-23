"""Secondary diagnostics. Never rebuild or overwrite the sealed selections."""

from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from pathlib import Path
import json

from paths_freeze import locked
from paths_front import VIDEOS
from paths_opt import prices
from paths_eval import write
from strata import pd, require, VIDEOS as OLD, locked as old_locked
from strata_timing import validate_corrections
from separation_eval import held_reference
from separation import group_tracks, rows
from prepare import context


def bridge_reasons(tasks, labels, folder, ends):
    """Diagnose an absent A->B and check reference support outside the gate."""
    ref = {(r.seq, r.old, r.new): r.audit for r in labels.itertuples()}
    seqs = {s for group in tasks.values() for s, _, _ in group}
    tracks = {s: group_tracks(rows(folder / s / "sort.txt")) for s in seqs}
    output = []
    for scope, pairs in tasks.items():
        counts = Counter()
        for s, a, b in pairs:
            x, y = tracks[s][a], tracks[s][b]
            gap = y[0, 0] - x[-1, 0] - 1
            require(0 <= gap <= 30, "Not an ordered in-window bridge")
            if (s, a, b) in ref:
                counts["present"] += 1
                counts["confirmed"] += int(ref[s, a, b] == "correct")
                continue
            if len(x) < 5:
                counts["short"] += 1
            elif context(x[-5:], y[0], len(x)) is None:
                counts["geometry"] += 1
            else:
                raise ValueError("Unexpected missing bridge")
            u, v = ends[s, a][3], ends[s, b][2]
            key = "unclear" if None in (u, v) else ("same" if u == v else "different")
            counts["absent_" + key] += 1
        output.append(
            dict(
                scope=scope,
                n=len(pairs),
                **{
                    k: counts[k]
                    for k in (
                        "present",
                        "confirmed",
                        "short",
                        "geometry",
                        "absent_same",
                        "absent_different",
                        "absent_unclear",
                    )
                }
            )
        )
    return pd.DataFrame(output)


def historical(locked14, folder, archive, corrections):
    t = old_locked(locked14)
    extra = validate_corrections(
        json.loads(corrections.read_text(encoding="utf-8-sig")), t["pilot"]
    )
    ends = {}
    labels = held_reference(t["roster"], folder, archive, OLD, endpoints=ends)
    ordered = []
    for r in extra[extra.answer == "both"].itertuples():
        a, b = sorted([r.new, r.winner], key=lambda j: ends[r.seq, j][0])
        ordered.append((r.seq, a, b))
    return bridge_reasons({"human14": ordered}, labels, folder, ends)


def held(t, folder, archive):
    ends = {}
    labels = held_reference(t["roster"], folder, archive, VIDEOS, endpoints=ends)
    ref = {(r.seq, r.old, r.new): r.audit for r in labels.itertuples()}
    dual = []
    for (s, i), v in t["pool"].groupby(["seq", "old"]):
        both = [k for k in v.new if ref[s, i, k] == "correct"]
        for a, b in combinations(sorted(both, key=lambda k: ends[s, k][0]), 2):
            if ends[s, a][1] < ends[s, b][0]:
                dual.append((s, a, b))
    plan = t["plan"]
    q = plan[(plan.scenario == "primary") & (plan.method == "joint") & (plan.b != -1)]
    hit = [
        (r.seq, r.a, r.b)
        for r in q.itertuples()
        if ref[r.seq, r.old, r.a] == ref[r.seq, r.old, r.b] == "correct"
    ]
    missed = []
    for r in t["automatic"].query('method=="path"').itertuples():
        s = r.seq
        if ref[s, r.old, r.new] != "correct":
            continue
        _, end, _, owner = ends[s, r.old]
        mid = [
            k
            for (vid, k), (a, b, h, l) in ends.items()
            if vid == s and h == l == owner and end < a <= b < r.start
        ]
        if mid:
            # Last same-ID fragment in the gap, one record per shortcut.
            k = max(mid, key=lambda j: ends[s, j][1])
            missed.append((s, k, r.new))
    return bridge_reasons(
        dict(ordered15=dual, joint15=hit, shortcut15=missed), labels, folder, ends
    )


def reprice(t):
    # Price the rest of the same events individually. Fixed membership for
    # one sensitivity check, reoptimized membership for the other scenarios.
    single = t["jobs"].query("b==-1")
    roles = {(r.seq, r.old, r.a): r.role for r in single.itertuples()}
    plan = t["plan"]
    rows = []
    for scenario, arm in [
        ("primary", "mixed"),
        ("primary", "full"),
        ("primary", "staged"),
        ("full", "full"),
        ("staged", "staged"),
        ("small", "mixed"),
        ("large", "mixed"),
    ]:
        prices_s = {k: v / 12000 for k, v in prices(arm).items()}
        baseline = single.role.map(prices_s).sum()
        for method, q in plan[plan.scenario == scenario].groupby("method"):
            bundles = q[q.b != -1]
            separate = sum(
                prices_s[roles[r.seq, r.old, j]]
                for r in bundles.itertuples()
                for j in (r.a, r.b)
            )
            covered = len(q) + len(bundles)
            priority = q.role.map(prices_s).sum()
            change = len(bundles) * prices_s["C"] - separate
            rows.append(
                dict(
                    scenario=scenario,
                    arm=arm,
                    method=method,
                    priced=len(single),
                    bundles=len(bundles),
                    priority_s=priority,
                    deferred_priced=len(single) - covered,
                    deferred_s=baseline + change - priority,
                    baseline_s=baseline,
                    completion_s=baseline + change,
                    extra_s=change,
                    break_even_C_s=separate / len(bundles) if len(bundles) else None,
                    observed_old_C_s=prices_s["C"],
                )
            )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for key in (
        "locked",
        "tracks",
        "toolkit-zip",
        "locked14",
        "tracks14",
        "corrections",
        "out",
    ):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    t = locked(a.locked)
    old = historical(a.locked14, a.tracks14, a.toolkit_zip, a.corrections)
    now = held(t, a.tracks, a.toolkit_zip)
    write(dict(bridges=pd.concat([old, now]), completion=reprice(t)), a.out)
