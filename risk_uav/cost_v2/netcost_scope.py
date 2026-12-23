"""Retrospective counts of strictly supported stopping opportunities. No human outcomes."""

from netcost_data import np, pd, PAIR, EVENT, require


def depth(d, leader):
    u = d.sort_values([leader, "old"], ascending=[False, True])
    ids = np.flatnonzero(u.direct.to_numpy())
    if not len(ids):
        return 0
    # Rows before the first reference-supported choice have already been seen.
    k = ids[0]
    return int((u.gap.iloc[k + 1 :] > u.gap.iloc[k]).sum())


def opportunities(t, x, pred, choices, i):
    net = choices[choices.method == "net"]
    q = t["automatic"]
    fixed = q[q.method == "fixed2"]
    net_ids = set(zip(net.seq, net.new))
    fixed_ids = set(zip(fixed.seq, fixed.new))
    d = x.merge(
        pred[PAIR + ["raw", "scene"]], on=PAIR, how="left", validate="one_to_one"
    )
    rows = []
    for (s, _, k), g in d.groupby(EVENT):
        if not (g.eligible.all() and len(g) >= 2):
            continue
        require(g.raw.notna().all(), "Missing leader")
        r = dict(
            seq=s,
            node=i,
            events=1,
            edges=len(g),
            supported=int(g.direct.any()),
            net_manual=(s, k) not in net_ids,
            common=(s, k) not in (net_ids | fixed_ids),
            size=len(g),
        )
        for m in ["score", "raw", "scene"]:
            lead = g.sort_values([m, "old"], ascending=[False, True]).iloc[0]
            r[m + "_hit"] = int(lead.direct)
            r[m + "_defer"] = depth(g, m)
        r["more"] = int(r["raw_defer"] > r["score_defer"])
        r["fewer"] = int(r["raw_defer"] < r["score_defer"])
        rows.append(r)
    return pd.DataFrame(rows)


def scope(v):
    rows = []
    for i, x in [("all", v), *v.groupby("node")]:
        for label, f in [
            ("all_eligible_multi", x),
            ("net_manual", x[x.net_manual]),
            ("both_manual", x[x.common]),
        ]:
            for limit in ["all", "2to4"]:
                u = f[f["size"] <= 4] if limit == "2to4" else f
                sums = (
                    u.drop(columns=["seq", "size", "node", "net_manual", "common"])
                    .sum()
                    .to_dict()
                )
                rows.append(dict(node=i, queue=label, width=limit, **sums))
    return pd.DataFrame(rows)
