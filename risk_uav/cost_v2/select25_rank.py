"""25L. Ranking diagnostics at the same graph, same quota, after sealing."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit

from capacity import RESULTS, check
from scene25_eval import save
from select25_eval import groups, inputs, metrics
from select25_fit import decompose, logits, source
from select25_freeze import roster
from select25_opt import price, witnesses


def pair_stats(d, z):
    total = hits = 0
    # Concordance over positive-negative direct-support pairs, with half ties.
    for ix in d:
        labels = ix.direct
        u = z.loc[ix.index].to_numpy()
        diff = u[labels][:, None] - u[~labels][None, :]
        hits += 2 * int((diff > 1e-10).sum()) + int((abs(diff) <= 1e-10).sum())
        total += diff.size
    return total, hits / (2 * total) if total else np.nan


def orders(v, s, rows):
    for node, d in groups(v):
        events = [
            g for _, g in d.groupby(["seq", "new"]) if g.direct.any() and len(g) > 1
        ]
        cameras = [g for _, g in d.groupby("seq")]
        for key in s:
            z = s[key]
            n, a = pair_stats(cameras, z)
            t, b = pair_stats(events, z)
            rows["ranking"].append(
                {
                    "node": node,
                    "model": key,
                    "video_pairs": n,
                    "video_auc": a,
                    "event_pairs": t,
                    "event_auc": b,
                    "informative_events": len(events),
                }
            )
    for seq, d in v.groupby("seq"):
        for pre in ("", "K_"):
            z = s.loc[d.index]
            a, b, c, e = (z[pre + key] for key in ("base", "S", "R", "RS"))
            offset = b - a
            check(
                offset.std() < 1e-10
                and abs((c - a).mean()) < 1e-10
                and np.allclose(e - c, offset, rtol=0, atol=1e-10),
                "Invalid decomposition",
            )
            entered = (expit(a) < 0.9) & (expit(e) >= 0.9)
            alone = expit(b) >= 0.9
            inner = expit(c) >= 0.9
            rows["decomposition"].append(
                {
                    "node": d.node.iloc[0],
                    "seq": seq,
                    "study": pre[:1] or "L",
                    "delta": offset.mean(),
                    "n": len(a),
                    "entered": entered.sum(),
                    "failed": (entered & ~d.strict_ok).sum(),
                    "shift_only": (entered & alone & ~inner).sum(),
                    "within_only": (entered & ~alone & inner).sum(),
                    "either": (entered & alone & inner).sum(),
                    "combined": (entered & ~alone & ~inner).sum(),
                    "shift_suffices_failed": (entered & alone & ~d.strict_ok).sum(),
                    "within_suffices_failed": (entered & inner & ~d.strict_ok).sum(),
                }
            )


def equal(v, s, rows):
    r = roster()
    by = pd.read_csv(
        RESULTS / "netcost/analysis/by_video.csv", usecols=["method", "seq", "auto"]
    )
    r["orig"] = r.seq.map(by[by.method.eq("count")].set_index("seq").auto)
    check(r.orig.sum() == 86, "Quota")
    for obj in ("logit", "probability"):
        selected = {}
        for key in s:
            if obj == "probability" and key.startswith("K_"):
                continue  # K probability controls are already archived.
            incoming = defaultdict(list)
            for seq, d in v.groupby("seq"):
                m = r.loc[r.seq.eq(seq)].iloc[0]
                z = s.loc[d.index, key]
                # Centered logits avoid changing the integer tie breaker under
                # a constant video shift. Precision is declared in the report.
                penalty = (
                    ((z.max() - z) * 10**9).round().astype("int64")
                    if obj == "logit"
                    else expit(z).map(price)
                )
                index = {(a.old, a.new): a.Index for a in d.itertuples()}
                weights = {edge: int(penalty.at[i]) for edge, i in index.items()}
                plans = witnesses(weights, max(int(m.fixed), int(m.orig)))
                for q in ("fixed", "orig"):
                    quota = int(m[q])
                    check(len(plans) > quota, "Unexpected quota infeasibility")
                    incoming[q].extend(index[e] for e in plans[quota])
            for q, ix in incoming.items():
                selected[key, q] = set(ix)
                ref = selected["K_base" if key.startswith("K_") else "base", q]
                for node, g in groups(r):
                    use = v.index.isin(ix) & v.seq.isin(g.seq)
                    d = v[use]
                    check(len(d) == g[q].sum(), "Different count")
                    rows["equal_volume"].append(
                        dict(
                            node=node,
                            model=key,
                            objective=obj,
                            quota=q,
                            changed=len(set(d.index) - ref),
                            **metrics(d, expit(s.loc[d.index, key])),
                        )
                    )
        if obj == "logit":
            for pre in ("", "K_"):
                for u, w in (("base", "S"), ("R", "RS")):
                    for q in ("fixed", "orig"):
                        check(
                            selected[pre + u, q] == selected[pre + w, q],
                            "Unexpected shift effect",
                        )


def run(k, run):
    v, s, _ = inputs(k, run)
    old = source(k, "scores")
    archived = decompose(logits(old.EAM), logits(old.ESAM), v.seq).add_prefix("K_")
    z = s[["base", "S", "R", "RS", "RSP", "RSI"]].join(archived)
    rows = defaultdict(list)
    orders(v, z, rows)
    equal(v, z, rows)
    save(rows, run / "report/rank")


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("k", "run"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    run(a.k, a.run)
