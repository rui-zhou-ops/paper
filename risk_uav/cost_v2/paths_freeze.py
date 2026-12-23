"""Lock all node 15 actions without loading any target reference file."""

import json
import argparse
from pathlib import Path

from strata import (
    PAIR,
    pd,
    np,
    require,
    digest,
    predict,
    structure,
    decide,
    manual,
    queues,
    RES,
)
from paths_front import VIDEOS
from paths_model import estimate
from paths_opt import prepare, decisions, options, schedules, packing

PUBLIC = RES / "paths"


def volume(graph, base):
    # Exploratory structural comparison at the frozen simple-score volume.
    out = []
    for s, v in graph[graph.live].groupby("seq"):
        cap = int(((base.method == "score") & (base.seq == s)).sum())
        slots = [(("from", r.old), ("to", r.new)) for r in v.itertuples()]
        for method, loss in [("vol_path", v.g), ("vol_id", 1 - v.p)]:
            gain = len(v) + 1 - loss.to_numpy()
            d = v.iloc[packing(slots, np.ones(len(v)), cap, gain)]
            out.append(d[PAIR].assign(method=method))
    return pd.concat(out, ignore_index=True)


def legacy_tables(folder, cache, videos=VIDEOS, *, keep_scores=False):
    raw, roster = predict(folder, videos)
    pool = structure(raw)
    base = decide(raw, pool, int(roster.events.sum()))
    old_queues = queues(manual(pool, base))
    print(roster[["seq", "events", "frames", "width"]], flush=True)
    pred, spans = estimate(cache, folder, videos)
    require(
        len(pred) == len(raw) and len(pred.merge(raw, on=PAIR)) == len(raw),
        "Candidate mismatch",
    )
    graph = prepare(pred, spans)
    auto = decisions(graph, pool)
    jobs = options(pool, graph, spans, auto)
    print(auto.groupby(["method", "seq"]).size(), jobs.role.value_counts(), flush=True)
    plan = schedules(jobs)
    return dict(
        **({"scores": raw[PAIR + ["score"]]} if keep_scores else {}),
        roster=roster,
        pool=pool,
        automatic=pd.concat([base, auto, volume(graph, base)], ignore_index=True),
        queues=old_queues,
        spans=spans,
        graph=graph,
        jobs=jobs,
        plan=plan,
    )


def seal(tables, out):
    out.mkdir(parents=True, exist_ok=False)
    receipt = {}
    for name, d in tables.items():
        require("audit" not in d, "Target labels not allowed")
        path = out / (name + ".csv")
        d.to_csv(path, index=False, lineterminator="\n", float_format="%.16g", mode="x")
        receipt[name] = digest(path)
    (out / "lock.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="ascii"
    )


def freeze(folder, cache, out):
    seal(legacy_tables(folder, cache), out)


def locked(folder, public=PUBLIC):
    receipt = json.loads((public / "lock.json").read_text())
    require(receipt == json.loads((folder / "lock.json").read_text()), "Wrong lock")
    tables = {}
    for key, sha in receipt.items():
        path = folder / (key + ".csv")
        require(digest(path) == sha, "Changed " + key)
        tables[key] = pd.read_csv(path)
        require("audit" not in tables[key], "Unexpected label")
    return tables


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("tracks", "cache", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    freeze(a.tracks, a.cache, a.out)
