"""Offline review simulation. A reference label is read for a manual query only.
The retrospective scorer is separate from the policy. Every original event is charged.
"""

import argparse
from collections import Counter, namedtuple
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
Edge = namedtuple("Edge", "seq new old start score")
DELAYS = (2, 5, 10)


def build(top, delay, minimum):
    """One outgoing edge per predecessor, chosen from the frozen offline batch."""
    # Intentionally do not pass ground truth, trajectory length, or future returns.
    d = top.loc[(top.delay == delay) & (top.score >= minimum), list(Edge._fields)]
    d = d.sort_values(
        ["seq", "score", "start", "new"], ascending=[True, False, True, True]
    )
    d = d.drop_duplicates(["seq", "old"]).sort_values(["seq", "start", "new"])
    roots, chains = {}, {}
    for edge in d.itertuples(index=False, name="Edge"):
        prev = (edge.seq, edge.old)
        root = roots.get(prev, prev)
        roots[edge.seq, edge.new] = root
        chain = chains.setdefault(root, [])
        if chain:
            assert chain[-1].new == edge.old and chain[-1].start < edge.start
        chain.append(edge)
    return list(chains.values())


def plan(chain, query, floor=0.4, radius=3, order="weak"):
    """Return [(edge, role, supporting_anchor_id)]. Only the callback sees an answer."""
    if not chain:
        return []
    if len(chain) == 1:
        return [(chain[0], "individual", None)]
    if order == "weak":
        j = min(range(len(chain)), key=lambda i: chain[i].score)
    elif order == "first":
        j = 0
    else:
        raise ValueError(order)
    anchor = chain[j]
    result = [(anchor, "anchor", None)]
    accepted = query(anchor)
    left = right = j
    if accepted:
        while left > 0 and j - left < radius and chain[left - 1].score >= floor:
            left -= 1
        while (
            right + 1 < len(chain)
            and right - j < radius
            and chain[right + 1].score >= floor
        ):
            right += 1
        result.extend(
            (chain[k], "auto", anchor.new) for k in range(left, right + 1) if k != j
        )
    return (
        result
        + plan(chain[:left], query, floor, radius, order)
        + plan(chain[right + 1 :], query, floor, radius, order)
    )


def simulate(chains, truth, accept, order, floor, radius):
    rows = []
    for cid, g in enumerate(chains):

        def ask(edge):
            k = (edge.seq, edge.new)
            return accept(k, truth[k])

        execution = plan(g, ask, floor, radius, order)
        rows.extend((e.seq, e.new, e.old, cid, role, ref) for e, role, ref in execution)
    return rows


def per_event(top, delay, rows):
    # Absence of a candidate never reduces cost: each uncovered case is charged.
    keys = top[top.delay == 0][["seq", "start", "new"]].copy()
    candidates = top.loc[top.delay == delay, ["seq", "new", "old", "score", "audit"]]
    table = keys.merge(candidates, on=["seq", "new"], how="left", validate="one_to_one")
    log = pd.DataFrame(
        rows, columns=["seq", "new", "old", "chain", "role", "anchor_new"]
    )
    table = table.merge(
        log, on=["seq", "new", "old"], how="left", validate="one_to_one"
    )
    table["role"] = table.role.fillna("individual")
    for key in ["old", "chain", "anchor_new"]:
        table[key] = table[key].astype("Int64")
    assert table.role.notna().sum() == len(keys)
    return table


def summarize(d):
    a = d[d.role == "auto"]
    count = Counter(a.audit)
    assert len(a) == sum(count[k] for k in ("correct", "unknown", "wrong", "returns"))
    return {
        "events": len(d),
        "auto": len(a),
        "review": len(d) - len(a),
        "anchors": int((d.role == "anchor").sum()),
        "correct": count["correct"],
        "unknown": count["unknown"],
        "wrong": count["wrong"],
        "returns": count["returns"],
        "upper": 1 - count["correct"] / len(a) if len(a) else np.nan,
    }


def stress(chains, truth, total, repeats=500):
    """Hypothetical manual response rates. They are NOT human measurements."""
    stats = []
    for scenario, tp, unknown, fp in [
        ("miss10", 0.90, 0, 0),
        ("mixed", 0.95, 0.10, 0.02),
        ("lenient", 0.95, 0.50, 0.05),
        ("all_unknown_pass", 1, 1, 0),
    ]:
        rng = np.random.default_rng(6030)
        stats_i = []
        for _ in range(repeats if scenario != "all_unknown_pass" else 1):
            rates = {"correct": tp, "unknown": unknown, "wrong": fp, "returns": fp}

            def observed(key, label, r=rates, gen=rng):
                return gen.random() < r[label]

            rows = simulate(chains, truth, observed, "weak", 0.40, 3)
            outcomes = Counter(
                truth[s, n] for s, n, _, _, role, _ in rows if role == "auto"
            )
            n = sum(outcomes.values())
            if n:
                stats_i.append(
                    [
                        total - n,
                        1 - outcomes["correct"] / n,
                        outcomes["wrong"] + outcomes["returns"],
                    ]
                )
        if stats_i:
            rev, risk, bad = np.array(stats_i).T
            stats.append(
                {
                    "scenario": scenario,
                    "replications": len(rev),
                    "approve_correct": tp,
                    "approve_unknown": unknown,
                    "approve_error": fp,
                    "review_mean": rev.mean(),
                    "upper_mean": risk.mean(),
                    "upper_p95": np.quantile(risk, 0.95),
                    "invalid_mean": bad.mean(),
                    "both_rate": ((rev < 2859) & (risk <= 0.1)).mean(),
                }
            )
    return stats


def run(case, inputs, out):
    top = pd.read_csv(inputs / f"{case}_top.csv.gz")
    results = []
    for delay in DELAYS:
        observed = top.loc[top.delay == delay]
        truth = {(r.seq, r.new): r.audit for r in observed.itertuples()}
        for cutoff in (0.15, 0.25, 0.35, 0.45, 0.55):
            chains = build(top, delay, cutoff)
            for order, rad in [
                ("weak", 3),
                ("first", 3),
                ("weak", 1),
                ("weak", 2),
                ("weak", 4),
            ]:
                actions = simulate(
                    chains, truth, lambda _, label: label == "correct", order, 0.40, rad
                )
                d = per_event(top, delay, actions)
                meta = {
                    "case": case,
                    "delay": delay,
                    "minimum": cutoff,
                    "floor": 0.4,
                    "radius": rad,
                    "order": order,
                }
                results.append({**meta, **summarize(d)})
                if cutoff == 0.25 and order == "weak" and rad == 3:
                    print(meta, summarize(d), flush=True)
                    d.to_csv(
                        out / f"{case}_d{delay}_ledger.csv.gz",
                        index=False,
                        compression={"method": "gzip", "mtime": 0},
                    )
                    byseq = pd.DataFrame(
                        [dict(seq=seq, **summarize(g)) for seq, g in d.groupby("seq")]
                    )
                    byseq.to_csv(
                        out / f"{case}_d{delay}_byseq.csv",
                        index=False,
                        float_format="%.9g",
                    )
                    if delay == 2 and case == "SORT30":
                        pd.DataFrame(stress(chains, truth, len(d))).to_csv(
                            out / "stress.csv", index=False, float_format="%.9g"
                        )
    pd.DataFrame(results).to_csv(
        out / f"{case}_chains.csv", index=False, float_format="%.9g"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", type=Path, default=HERE / "results")
    p.add_argument("--out", type=Path, default=HERE / "results")
    opts = p.parse_args()
    opts.out.mkdir(exist_ok=True, parents=True)
    for case in ("SORT30", "ByteTrack30"):
        run(case, opts.inputs, opts.out)
