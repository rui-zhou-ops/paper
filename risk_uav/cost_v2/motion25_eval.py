"""Select from predictions alone, then evaluate against the original development reference."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from capacity import LIMIT, RESULTS, UNIT, profile
from motion25_fit import BASE, BATCH, PAIR, development, require
from netcost_opt import solve
from paths_opt import packing, prepare

ARCHIVE = RESULTS / "netcost" / "analysis"
LABELS = ["audit", "direct", "strict_ok", "skipped"]


def load_scores(path):
    require(
        sha256(path.read_bytes()).hexdigest()
        == path.with_suffix(".sha256").read_text(),
        "Changed predictions",
    )
    scores = pd.read_csv(path, float_precision="round_trip")
    methods = [c for c in scores if c not in PAIR]
    require(
        len(scores) == 5510
        and len(methods) == 23
        and not set(LABELS) & set(scores)
        and not scores.duplicated(PAIR).any()
        and scores[methods].notna().all().all(),
        "Scores",
    )
    return scores, methods


def price(p):
    return UNIT - round(float(p) * 10**15) * 10**5


def graph(inputs, spans):
    require(
        set(inputs) == set(PAIR + ["p"]) and inputs.p.between(0, 1).all(),
        "Invalid decision input",
    )
    g = prepare(inputs.assign(bad=1 - inputs.p), spans)
    require(g.live.all(), "Ineligible edge")
    return g[g.p.ge(0.5) & g.bridge.lt(0.5)]


def equal_volume(d, n):
    if n == 0 or not len(d):
        return d.iloc[:0]
    slots = [[("head", r.new), ("tail", r.old)] for r in d.itertuples()]
    return d.iloc[
        packing(slots, np.ones(len(slots)), n, 1 + d.p.to_numpy() / (len(d) + 1))
    ]


def decisions(scores, spans, m, quota):
    d = scores[PAIR].assign(p=scores[m])
    filtered = graph(d, spans)
    picked = set()
    diagnostics = {q: set() for q in quota}
    for s, v in d.groupby("seq"):
        u = filtered.loc[filtered.seq.eq(s)]
        p = solve(u, "count", 0.1, 0, 1) if len(u) else u
        curve = profile({(r.old, r.new): price(r.p) for r in u.itertuples()})
        cap = max(k for k, w in enumerate(curve) if w <= k * LIMIT)
        require(
            len(p) == cap and sum(price(w) for w in p.p) <= cap * LIMIT,
            "Capacity or budget",
        )
        picked.update(p.index)
        for key, by in quota.items():
            diagnostics[key].update(equal_volume(v, int(by[s])).index)
    require(
        not any(
            (n and s not in set(d.seq)) for by in quota.values() for s, n in by.items()
        ),
        "Quota outside graph",
    )
    return pd.DataFrame(
        dict(
            p=d.p,
            pick=d.index.isin(picked),
            frozen=d.index.isin(filtered.index),
            **{q: d.index.isin(z) for q, z in diagnostics.items()},
        )
    )


def counts(a):
    n = len(a)
    bad = n - int(a.strict_ok.sum())
    return {
        "auto": n,
        "correct": n - bad,
        "failed": bad,
        "unknown": a.audit.eq("unknown").sum(),
        "wrong": a.audit.eq("wrong").sum(),
        "returns": a.audit.eq("returns").sum(),
        "skip": a.skipped.sum(),
        "direct": a.direct.sum(),
        "risk": bad / n if n else np.nan,
        "predicted_loss": 1 - a.p.mean() if n else np.nan,
    }


def assess(v, total, fixed):
    chosen = v[v.pick]
    vals = counts(chosen)
    n = len(chosen)
    return dict(
        events=total,
        fixed=fixed,
        eligible=len(v),
        frozen=v.frozen.sum(),
        manual=total - n,
        vs_fixed=n - fixed,
        **vals,
        passes=bool(n > fixed and 10 * vals["failed"] <= n),
        active=chosen.seq.nunique(),
        over=sum(10 * (~g.strict_ok).sum() > len(g) for _, g in chosen.groupby("seq")),
        largest=chosen.groupby("seq").size().max() if n else 0,
    )


def subsets(roster):
    yield "all", roster
    yield from roster.groupby("node")


def paired(v):
    added = v[v.pick & ~v.base_pick]
    lost = v[~v.pick & v.base_pick]
    delta = (v.p - v.direct.astype(int)).abs() - (v.base_p - v.direct.astype(int)).abs()
    high = v.p >= 0.9
    return {
        "n": len(v),
        "up": (v.p > v.base_p).sum(),
        "down": (v.p < v.base_p).sum(),
        "improved": (delta < 0).sum(),
        "worse": (delta > 0).sum(),
        "kept": (v.pick & v.base_pick).sum(),
        "added": len(added),
        "added_direct": added.direct.sum(),
        "added_bad": (~added.strict_ok).sum(),
        "lost": len(lost),
        "lost_direct": lost.direct.sum(),
        "lost_bad": (~lost.strict_ok).sum(),
        "high": high.sum(),
        "high_direct": v[high].direct.sum(),
        "high_expected": v[high].p.sum(),
        "high_unknown": v[high].audit.eq("unknown").sum(),
        "brier": ((v.p - v.direct.astype(int)) ** 2).mean(),
    }


def tabulate(z, roster, method, targets, rows):
    for node, r in subsets(roster):
        v = z[z.seq.isin(r.seq)]
        info = {"node": node, "method": method}
        rows["summary"].append(dict(**info, **assess(v, r.events.sum(), r.fixed.sum())))
        rows["changes"].append(dict(**info, **paired(v)))
        for key, by in targets.items():
            n = sum(by[s] for s in r.seq)
            a = v[v[key]]
            rows["volume"].append(
                dict(
                    **info,
                    reference=key,
                    requested=n,
                    shortfall=n - len(a),
                    **counts(a),
                )
            )
    for r in roster.itertuples():
        v = z[z.seq == r.seq]
        rows["video"].append(
            dict(node=r.node, seq=r.seq, method=method, **assess(v, r.events, r.fixed))
        )


def geometry(v):
    rows = []
    for label, q in [
        ("all", v),
        ("direct", v[v.direct]),
        ("skip", v[v.skipped]),
        ("wrong", v[v.audit == "wrong"]),
        ("unknown", v[v.audit == "unknown"]),
    ]:
        x = q[q.C_ok.eq(1)]
        rows.append(
            {
                "label": label,
                "n": len(q),
                "stable": len(x),
                "raw_median": x.T_worst.median(),
                "stabilized_median": x.CT_worst.median(),
                "better": (x.CT_gain > 0).sum(),
                "worse": (x.CT_gain < 0).sum(),
                "shift_median": x.C_shift.median(),
                "third_median": q.R_third.median(),
                "unique_median": q.R_unique.median(),
            }
        )
    return rows


def run(root, evidence, pred, out):
    scores, methods = load_scores(pred / "scores.csv")
    data, v = development(root, evidence)
    spans = pd.concat([t["spans"] for t, x in data.values()], ignore_index=True)
    roster = pd.concat(
        [t["roster"][["seq", "events"]].assign(node=i) for i, (t, x) in data.items()],
        ignore_index=True,
    )
    old = pd.read_csv(ARCHIVE / "by_video.csv")
    targets = {
        q: old[old.method == q].set_index("seq").auto.to_dict()
        for q in ("count", "fixed2")
    }
    roster["fixed"] = roster.seq.map(targets["fixed2"])
    require(
        roster.events.sum() == 2181
        and roster.fixed.sum() == 264
        and set(roster.node) == set(BATCH),
        "Denominators",
    )
    require(scores[PAIR].equals(v[PAIR]), "Pair order")
    rows = {name: [] for name in ("summary", "changes", "volume", "video")}
    rows["geometry"] = geometry(v)
    for method in [BASE] + [m for m in methods if m != BASE]:
        predonly = decisions(scores, spans, method, targets)
        if method == BASE:
            ref = predonly[["pick", "p"]].add_prefix("base_")
        z = v[PAIR + LABELS].join(predonly).join(ref)
        tabulate(z, roster, method, targets, rows)
        a = rows["summary"][-5]
        print(method, a["auto"], a["failed"], a["direct"], flush=True)
    out.mkdir(parents=True, exist_ok=False)
    for key, items in rows.items():
        pd.DataFrame(items).to_csv(
            out / (key + ".csv"), index=False, float_format="%.12g", lineterminator="\n"
        )
    pd.read_csv(evidence / "registration.csv").to_csv(
        out / "registration.csv", index=False, float_format="%.12g", lineterminator="\n"
    )


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("root", "evidence", "pred", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    run(args.root, args.evidence, args.pred, args.out)
