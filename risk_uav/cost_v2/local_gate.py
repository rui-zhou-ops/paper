"""Exploratory transfer from paid anchor responses to singleton chains in that video."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from chains import build, per_event, simulate, summarize

ROOT = Path(__file__).resolve().parent


def extend(records, groups, answers, nmin=10, minimum=0.70, threshold=0.70):
    """Only known manual answers count. No label or automatic decision is a vote."""
    support = Counter(s for s, n in answers)
    votes = Counter(s for (s, n), answer in answers.items() if answer)
    output = []
    for s, n, old, cid, role, ref in records:
        if (
            len(groups[cid]) == 1
            and support[s] >= nmin
            and votes[s] / support[s] >= minimum
            and groups[cid][0].score >= threshold
        ):
            role = "auto"
        output.append((s, n, old, cid, role, ref))
    return output


def trial(groups, truth, prob=None, rng=None):
    answers = {}

    def ask(key, label):
        answer = label == "correct" if prob is None else rng.random() < prob[label]
        answers[key] = answer
        return answer

    return simulate(groups, truth, ask, "weak", 0.40, 3), answers


def stress(groups, truth, total):
    for name, tp, un, fp in [
        ("miss10", 0.90, 0, 0),
        ("mixed", 0.95, 0.10, 0.02),
        ("lenient", 0.95, 0.50, 0.05),
        ("all_unknown_pass", 1, 1, 0),
    ]:
        stats = []
        rng = np.random.default_rng(6030)
        rates = {"correct": tp, "wrong": fp, "unknown": un, "returns": fp}
        for _ in range(1 if name == "all_unknown_pass" else 500):
            records, answers = trial(groups, truth, rates, rng)
            auto = Counter(
                truth[s, n]
                for s, n, _, _, role, _ in extend(records, groups, answers)
                if role == "auto"
            )
            m = sum(auto.values())
            stats.append(
                [total - m, 1 - auto["correct"] / m, auto["wrong"] + auto["returns"]]
            )
        n, r, e = np.array(stats).T
        yield {
            "scenario": name,
            "replications": len(n),
            "approve_correct": tp,
            "approve_unknown": un,
            "approve_error": fp,
            "review_mean": n.mean(),
            "upper_mean": r.mean(),
            "upper_p95": np.quantile(r, 0.95),
            "invalid_mean": e.mean(),
            "both_rate": ((n < 2859) & (r <= 0.10)).mean(),
        }


def run(path):
    top = pd.read_csv(path / "SORT30_top.csv.gz")
    outcomes = []
    for delay in (2, 5, 10):
        truth = {(r.seq, r.new): r.audit for r in top[top.delay == delay].itertuples()}
        groups = build(top, delay, 0.25)
        actions, answers = trial(groups, truth)
        for support in (5, 10, 20):
            for approval in (0.6, 0.7, 0.8, 0.9):
                for threshold in (0.6, 0.7, 0.8):
                    rows = extend(
                        actions, groups, answers, support, approval, threshold
                    )
                    d = per_event(top, delay, rows)
                    outcomes.append(
                        dict(
                            delay=delay,
                            support=support,
                            approval=approval,
                            threshold=threshold,
                            **summarize(d),
                        )
                    )
                    if (support, approval, threshold) == (10, 0.7, 0.7):
                        d["singleton_auto"] = (d.role == "auto") & d.anchor_new.isna()
                        d.to_csv(
                            path / f"SORT30_d{delay}_extended.csv.gz",
                            index=False,
                            compression={"method": "gzip", "mtime": 0},
                        )
                        print(delay, summarize(d), flush=True)
                        if delay == 2:
                            pd.DataFrame(stress(groups, truth, len(d))).to_csv(
                                path / "extended_stress.csv",
                                index=False,
                                float_format="%.9g",
                            )
    pd.DataFrame(outcomes).to_csv(
        path / "extended_grid.csv", index=False, float_format="%.9g"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results", type=Path, default=ROOT / "results")
    run(p.parse_args().results)
