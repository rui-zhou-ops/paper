"""25K. Freeze decisions before joining references. No historical models re-fitted."""

from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from motion25_eval import (
    ARCHIVE,
    LABELS,
    decisions,
    development,
    load_scores,
    price,
    profile,
    subsets,
    tabulate,
)
from scene25_evidence import REASONS, SCENE
from scene25_fit import ARMS, PAIR, PRIMARY, cached, require


def save(rows, out):
    out.mkdir(parents=True, exist_ok=False)
    for name, items in rows.items():
        pd.DataFrame(items).to_csv(
            out / (name + ".csv"),
            index=False,
            float_format="%.12g",
            lineterminator="\n",
        )


def calibration(p, y):
    n = len(y)
    if not n:
        return {"n": 0}
    table = pd.DataFrame({"p": p, "y": y.astype(int)})
    g = table.groupby(np.minimum((p * 10).astype(int), 9))
    return {
        "n": n,
        "expected": p.sum(),
        "observed": y.sum(),
        "brier": ((p - y.astype(int)) ** 2).mean(),
        "ece": (g.p.sum() - g.y.sum()).abs().sum() / n,
        "auc": roc_auc_score(y, p) if y.nunique() > 1 else np.nan,
    }


def endpoints(e, v, rows):
    uses = []
    for head, side in enumerate(("old", "new")):
        d = v[["seq", side, "q_" + side]].copy()
        d.columns = ["seq", "track", "p"]
        d["head"] = head
        uses.append(d)
    keys = ["seq", "track", "head"]
    g = pd.concat(uses, ignore_index=True).groupby(keys)
    require(g.p.nunique().max() == 1, "Multiple endpoint estimates")
    a = (
        g.p.agg(["first", "size"])
        .reset_index()
        .rename(columns={"first": "p", "size": "uses"})
    )
    b = e.merge(a, on=keys, how="left", validate="one_to_one")
    b["known"] = b.reason.eq("ok")
    for node, r in subsets(b):
        for group, w in [
            ("all", r),
            ("used", r[r.uses.notna()]),
            ("old", r[r.uses.notna() & r["head"].eq(0)]),
            ("new", r[r.uses.notna() & r["head"].eq(1)]),
        ]:
            rows["endpoints"].append(
                dict(
                    node=node,
                    group=group,
                    n=len(w),
                    uses=int(w.uses.sum()),
                    **{k: w.reason.eq(k).sum() for k in REASONS},
                )
            )
        u = r[r.uses.notna()]
        for key in ("p", "quality3", "byte3", "det3"):
            for level, sub in [
                ("all", u),
                ("low", u[u[key] < 0.5]),
                ("mid", u[u[key].between(0.5, 0.9, inclusive="left")]),
                ("high", u[u[key] >= 0.9]),
            ]:
                rows["reliability"].append(
                    dict(
                        node=node,
                        signal=key,
                        level=level,
                        **calibration(sub[key], sub.known),
                    )
                )
    for head, side in enumerate(("old", "new")):
        index = b[b["head"] == head].set_index(["seq", "track"])
        v[side + "_status"] = index.reason.loc[
            pd.MultiIndex.from_frame(v[["seq", side]])
        ].values
    old = v.old_status.ne("ok")
    new = v.new_status.ne("ok")
    require((v.audit.eq("unknown") == (old | new)).all(), "Endpoint partition")
    v["source"] = np.select([old & new, old, new], ["both", "old", "new"], "known")


def cause(w, info):
    u = w[w.audit == "unknown"]
    return dict(
        **info,
        n=len(w),
        failed=(~w.strict_ok).sum(),
        wrong=w.audit.eq("wrong").sum(),
        unknown=len(u),
        old_only=u.source.eq("old").sum(),
        new_only=u.source.eq("new").sum(),
        both=u.source.eq("both").sum(),
        **{k: (u.old_status.eq(k) | u.new_status.eq(k)).sum() for k in REASONS[1:]},
    )


def inputs(root, j, cache):
    data, d = development(root, j / "evidence")
    v = cached(cache / "input", "edges")
    e = cached(cache / "input", "endpoints")
    scores = cached(cache / "pred", "scores")
    require(
        v[PAIR + LABELS].equals(d[PAIR + LABELS]) and scores[PAIR].equals(v[PAIR]),
        "Label join",
    )
    path = j / "pred/scores.csv"
    require(
        sha256(path.read_bytes()).hexdigest()
        == "aa616be752c6f836f906811baac420f645793085812cd93e4c773facca83b7fd",
        "J scores",
    )
    old, _ = load_scores(path)
    require(old[PAIR].equals(v[PAIR]), "Historical order")
    spans = pd.concat([t["spans"] for t, _ in data.values()], ignore_index=True)
    r = pd.concat(
        [t["roster"][["seq", "events"]].assign(node=i) for i, (t, _) in data.items()],
        ignore_index=True,
    )
    arch = pd.read_csv(ARCHIVE / "by_video.csv")
    quota = {
        q: arch[arch.method == q].set_index("seq").auto.to_dict()
        for q in ("count", "fixed2")
    }
    r["fixed"] = r.seq.map(quota["fixed2"])
    require(
        r.seq.nunique() == len(r) == 24
        and r.events.sum() == 2181
        and r.fixed.sum() == 264,
        "Roster",
    )
    return r, v.join(scores[["q_old", "q_new"]]), e, scores, spans, quota, old


def diagnostics(rows, v, r, m, p):
    for node, g in subsets(r):
        u = v[v.seq.isin(g.seq)]
        a = p.loc[u.index]
        for level, z in [
            ("all", a),
            ("mid", a[(a >= 0.5) & (a < 0.9)]),
            ("high", a[a >= 0.9]),
        ]:
            w = u.loc[z.index]
            rows["calibration"].append(
                dict(
                    node=node,
                    method=m,
                    level=level,
                    unknown=w.audit.eq("unknown").sum(),
                    wrong=w.audit.eq("wrong").sum(),
                    skip=w.skipped.sum(),
                    **calibration(z, w.direct),
                )
            )
        if m in (PRIMARY, "scene_RT", "stack_CRT"):
            rows["causes"].append(
                cause(u[a >= 0.9], {"node": node, "group": m + "_high"})
            )


def run(root, j, cache, out):
    r, v, e, scores, spans, quota, old = inputs(root, j, cache)
    rows = defaultdict(list)
    endpoints(e, v, rows)
    for node, g in subsets(r):
        w = v[v.seq.isin(g.seq)]
        rows["causes"].append(cause(w, {"node": node, "group": "eligible"}))
        for status, u in [
            ("direct", w[w.direct]),
            ("skip", w[w.skipped]),
            ("wrong", w[w.audit.eq("wrong")]),
            ("unknown", w[w.audit.eq("unknown")]),
        ]:
            rows["middle"].append(
                {
                    "node": node,
                    "status": status,
                    "n": len(u),
                    "any_middle": u.m_total.gt(0).sum(),
                    "long": u.m_long.gt(0).sum(),
                    "near": u.m_near.gt(0).sum(),
                }
            )
    for z in r.itertuples():
        w = v[v.seq == z.seq]
        rows["scenes"].append(
            dict(
                **cause(w, {"node": z.node, "seq": z.seq}),
                direct=w.direct.sum(),
                skip=w.skipped.sum(),
                support=w.q_old.combine(w.q_new, np.minimum).mean(),
                **{k: w[k].mean() for k in SCENE},
            )
        )
    for m in ("scene_RT", "stack_CRT"):
        diagnostics(rows, v, r, m, old[m])
    private = v[PAIR + LABELS].copy()
    for m in ARMS:
        select = decisions(scores[PAIR + [m]], spans, m, quota)
        if m == "base":
            base = select[["pick", "p"]].add_prefix("base_")
        private[m] = select.frozen
        z = v[PAIR + LABELS].join(select).join(base)
        tabulate(z, r, m, quota, rows)
        diagnostics(rows, v, r, m, scores[m])
        for node, g in subsets(r):
            w = v[select.pick & v.seq.isin(g.seq)]
            rows["causes"].append(cause(w, {"node": node, "group": m}))
        for s, u in z.groupby("seq"):
            a = u[u.frozen]
            c = profile({(h.old, h.new): price(h.p) for h in a.itertuples()})
            b = u[u.pick]
            require(c[len(b)] == sum(map(price, b.p)), "Suboptimal price")
            for k, val in enumerate(c[: len(b) + 1]):
                rows["frontier"].append(
                    {"method": m, "seq": s, "k": k, "cost": str(val)}
                )
        info = rows["summary"][-5]
        print(
            m,
            info["auto"],
            info["failed"],
            info["unknown"],
            info["skip"],
            info["direct"],
            flush=True,
        )
    tmp = cache / "frozen.csv"
    private.to_csv(tmp, mode="x", index=False, lineterminator="\n")
    save(rows, out)


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("root", "j", "cache", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    run(a.root, a.j, a.cache, a.out)
