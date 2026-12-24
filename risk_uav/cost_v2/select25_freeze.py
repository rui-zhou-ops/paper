"""25L. Decision process has no reference, model fitting or access to the K folder."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

import pandas as pd
from scipy.special import expit

from capacity import RESULTS, check
from select25_opt import ARMS, MODELS, allocation, choices, spec

KEY = ["node", "seq", "start", "new", "old"]


def read_scores(path):
    check(
        sha256(path.read_bytes()).hexdigest()
        == path.with_suffix(".sha256").read_text(),
        "Input digest",
    )
    return pd.read_csv(path, float_precision="round_trip")


def roster():
    v = pd.read_csv(
        RESULTS / "scene25/video.csv",
        usecols=["method", "node", "seq", "events", "fixed"],
    )
    z = v.loc[v.method.eq("base")].drop(columns="method").reset_index(drop=True)
    check(
        len(z) == z.seq.nunique() == 24
        and z.events.sum() == 2181
        and z.fixed.sum() == 264,
        "Roster",
    )
    return z


def freeze(scores, r):
    check(
        set(scores) == {*KEY, *MODELS, "q"}
        and not scores.duplicated(KEY).any()
        and len(scores) == 5510
        and set(scores.seq) == set(r.loc[r.events.gt(0), "seq"]),
        "Decision inputs",
    )
    check(
        scores.node.equals(scores.seq.map(r.set_index("seq").node)), "Wrong camera fold"
    )
    decision = scores[KEY].copy()
    summary = []
    prices = []
    for m in MODELS:
        per = {}
        paths = {}
        sizes = {}
        for s in sorted(r.seq):
            d = scores[scores.seq.eq(s)]
            by = {(row.old, row.new): row.Index for row in d.itertuples()}
            check(len(by) == len(d), "Duplicate pair")
            plans, table, n = choices(
                {e: expit(scores.at[ix, m]) for e, ix in by.items()},
                {e: scores.at[ix, "q"] for e, ix in by.items()},
            )
            per[s] = table
            paths[s] = [[by[e] for e in path] for path in plans]
            sizes[s] = n
            for k, (p, u, h) in enumerate(table):
                prices.append(
                    {
                        "model": m,
                        "seq": s,
                        "k": k,
                        "cost": str(p),
                        "lower": str(u),
                        "actual_proxy": str(h),
                    }
                )
        for arm in ARMS:
            code, guard = spec(arm)
            if code != m:
                continue
            mask = pd.Series(False, index=scores.index)
            for node, batch in r.groupby("node"):
                # No allocation across independently held folds.
                by_video = {s: per[s] for s in batch.seq}
                quotas = allocation(by_video, guard)
                for s, k in quotas.items():
                    mask.loc[paths[s][k]] = True
                    summary.append(
                        {
                            "method": arm,
                            "node": node,
                            "seq": s,
                            "auto": k,
                            "cap": len(per[s]) - 1,
                            "frozen": sizes[s],
                        }
                    )
            decision[arm] = mask
    check(len(summary) == len(ARMS) * 24 and len(decision) == 5510, "Coverage")
    return {
        "decisions": decision,
        "curves": pd.DataFrame(prices),
        "quotas": pd.DataFrame(summary),
    }


def save(out, rows):
    out.mkdir(parents=True, exist_ok=False)
    for name, table in rows.items():
        path = out / (name + ".csv")
        table.to_csv(path, index=False, lineterminator="\n")
        path.with_suffix(".sha256").write_text(sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--run", type=Path, required=True)
    run = p.parse_args().run
    save(run / "sealed", freeze(read_scores(run / "fit/scores.csv"), roster()))
