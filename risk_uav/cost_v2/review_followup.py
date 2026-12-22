"""Retrospective sensitivity of chain propagation. Generate a masked local review if requested."""

import argparse
import base64
import json
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from replay_review import HERE, KEYS, outcome_counts, require


def scored(x, top):
    require(
        not x.status.eq("scene_suggested").any(),
        "Use a plain chain run for this analysis",
    )
    features = [*KEYS, "old", "identity", "observable"]
    a = x.loc[x.status.eq("suggested")]
    s = a.merge(
        top.loc[top.delay == 2, features],
        on=features[:-2],
        validate="one_to_one",
        how="left",
    )
    s["anchor_start"] = s.anchor_id.map(x.set_index("id").start)
    require(
        s[["anchor_start", "identity", "observable"]].notna().all().all(),
        "Unmatched score or anchor",
    )
    require((s.start != s.anchor_start).all(), "Inconsistent event times")
    return s


def flags(s, identity, observable=0.0):
    """Block an edge and all dependents farther from that anchor in the same direction."""
    distance = s.start - s.anchor_start
    d = s.assign(right=distance.gt(0), distance=distance.abs()).sort_values("distance")
    d["direct"] = d.identity.lt(identity) | d.observable.lt(observable)
    d["blocked"] = d.groupby(["anchor_id", "right"]).direct.cummax()
    return d.sort_values("id")


def screen(folder, threshold):
    info = json.loads((folder / "summary.json").read_text(encoding="utf8"))
    events = pd.read_csv(folder / "events.csv")
    s = scored(events, pd.read_csv(HERE / "results/SORT30_top.csv.gz"))
    require(
        len(s) == info["auto"] and len(events) == info["events"],
        "Run directory mismatch",
    )
    require(0 <= threshold <= 1, "Threshold out of range")
    rows = []
    for identity, observable in sorted(
        {(t, 0.0) for t in [0, 0.80, 0.90, 0.95, 0.98, 0.99, threshold]}
        | {(threshold, t) for t in [0.50, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]}
    ):
        d = flags(s, identity, observable)
        kept = d[~d.blocked]
        m = outcome_counts(kept)
        charge = len(events) - len(kept)
        rows.append(
            dict(
                identity=identity,
                observable=observable,
                direct=int(d.direct.sum()),
                dependent=int((d.blocked & ~d.direct).sum()),
                review=charge,
                saved=info["baseline"] - charge,
                auto=len(kept),
                **m,
                upper=1 - m["correct"] / len(kept) if len(kept) else None,
            )
        )
    pd.DataFrame(rows).to_csv(
        folder / "sensitivity.csv", index=False, encoding="utf-8-sig"
    )
    d = flags(s, threshold)
    selected = d[d.blocked].copy()
    selected["threshold"] = threshold
    selected.to_csv(folder / "followup_key.csv", index=False, encoding="utf-8-sig")
    return selected.id.tolist()


def catalog():
    text = (HERE / "review_chains.html").read_text(encoding="utf8")
    groups = json.loads(re.search(r"const groups=(.*);", text).group(1))
    return {r["id"]: r for g in groups for r in g}


def offline(ids, cache, output):
    sys.path.insert(0, str(HERE.parent))
    from review import obtain

    require(ids, "No cases for this threshold")
    cases = catalog()
    fields = ["id", "seq", "old", "new", "start", "before", "after"]
    masked = [{k: cases[i][k] for k in fields} for i in ids]
    random.Random(6030).shuffle(masked)
    paths = sorted({f["path"] for r in masked for f in r["before"] + r["after"]})
    require(
        all(re.fullmatch(r"M\d{4}/img\d{6}\.jpg", p) for p in paths),
        "Unexpected image path",
    )
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda p: obtain(cache, p), paths))
    data = {
        p: base64.b64encode((cache / p).read_bytes()).decode("ascii") for p in paths
    }
    template = (HERE.parent / "review.html").read_text(encoding="utf8")
    text = (
        template.replace("uavdt-6030-r1-", "uavdt-chain-check-v1-")
        .replace("uavdt-review.csv", "chain-followup.csv")
        .replace("轨迹身份复核", "相邻连接复核")
        .replace("车辆身份复核", "相邻连接复核")
        .replace("__CASES__", json.dumps(masked))
        .replace("__IMAGES__", json.dumps(data))
    )
    output.write_text(text, encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--identity", type=float, default=0.95)
    p.add_argument(
        "--cache",
        type=Path,
        help="Optional. Fetch missing frames and create a local offline review.",
    )
    opts = p.parse_args()
    ids = screen(opts.folder, opts.identity)
    print(f"{len(ids)} events selected for additional review")
    if opts.cache and ids:
        offline(ids, opts.cache, opts.folder / "followup.html")
