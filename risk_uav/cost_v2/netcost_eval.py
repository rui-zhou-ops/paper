"""Development replay: archived controls, nested estimates, per-scene risks and break-even costs."""

from argparse import ArgumentParser
from netcost_scope import opportunities, scope
from threadpoolctl import threadpool_limits
from netcost_model import nested, inputs, cost_models, time_scores, CALIBRATORS
from netcost_data import BATCHES, PAIR, EVENT, np, pd, Path, require, cohorts, timing
from netcost_opt import OPTIONS, allocate, best
from proximal_history import write
from proximal_freeze import read_locked, PUBLIC as PRE
from sklearn.metrics import average_precision_score

BASE = ("fixed2", "score", "fixed_volume", "joint22")
LABELS = ["audit", "direct", "strict_ok", "skipped"]
OLD = ("reliability", "multiframe", "effort", "proximal/legacy")


def archives():
    out = {}
    for file in ["automatic", "allocation"]:
        parts = []
        for i, name in zip(BATCHES, OLD, strict=True):
            t = pd.read_csv(PRE.parent / name / (file + ".csv"))
            require(
                len(t) == 41 if file == "automatic" else len(t) in (15, 18),
                "Controls missing",
            )
            parts.append(t.assign(node=i))
        out[file] = pd.concat(parts, ignore_index=True)
    out["previous"] = pd.read_csv(PRE / "analysis/decisions.csv")
    return out


def diagnostics(d):
    rows = []
    order = []
    for node, x in [("all", d), *d.groupby("node")]:
        tops = best(x, "raw")
        for model in CALIBRATORS:
            first = best(x, model)
            order.append(
                dict(
                    node=node,
                    model=model,
                    ranked=len(first),
                    direct=first.direct.sum(),
                    correct=first.strict_ok.sum(),
                    changed=(first.old.to_numpy() != tops.old.to_numpy()).sum(),
                    wrong=first.audit.eq("wrong").sum(),
                    unknown=first.audit.eq("unknown").sum(),
                )
            )
            for level, g in [
                ("eligible", x),
                ("top", first),
                ("high", x[x[model] >= 0.9]),
                ("raw_high", x[x.raw >= 0.9]),
            ]:
                for target in ["strict_ok", "direct"]:
                    if target == "strict_ok" and model == "raw":
                        continue
                    p = g[model if target == "direct" else model + "_strict_ok"]
                    y = g[target].astype(float)
                    bins = pd.cut(p, np.linspace(0, 1, 11), include_lowest=True)
                    err = p - y
                    rows.append(
                        dict(
                            node=node,
                            model=model,
                            target=target,
                            subset=level,
                            n=len(p),
                            matches=y.sum(),
                            p=p.mean(),
                            rate=y.mean(),
                            gap=err.mean(),
                            brier=(err**2).mean(),
                            ece=(
                                err.groupby(bins, observed=True).sum().abs().sum()
                                / len(p)
                                if len(p)
                                else np.nan
                            ),
                            ap=average_precision_score(y, p) if y.sum() else np.nan,
                        )
                    )
    return dict(calibration=pd.DataFrame(rows), leaders=pd.DataFrame(order))


def controls(base, i, t, x, pred, clock):
    q = t["automatic"]
    v = q[q.method.isin(BASE)].copy()
    joint = read_locked(
        base.parent / "node22" / "pred" / f"node{i}", PRE / "pred" / f"node{i}"
    )["choices"]
    prev = joint[joint.method == "joint"][PAIR].assign(method="joint22")
    v = pd.concat([v, prev], ignore_index=True)
    # A missed event uses the same foregone first review in all comparisons.
    keys = pd.concat([best(pred, "raw")[PAIR], best(x, "score")[PAIR]]).drop_duplicates(
        EVENT
    )
    fee = keys.merge(clock, on=PAIR, validate="one_to_one")
    y = v.merge(fee[EVENT + ["gamma"]], on=EVENT, validate="many_to_one")
    require(len(y) == len(v), "Lost baseline actions")
    return y.rename(columns={"gamma": "seconds"}).assign(p=np.nan)


def summarize_events(c, roster):
    rows = []
    for node, vs in [("all", roster), *roster.groupby("node")]:
        blocks = [("total", vs)]
        if node != "all":
            blocks += list(vs.groupby("seq"))
        for s, g in blocks:
            events = g.events.sum()
            v = c[c.seq.isin(g.seq)]
            fixed = v[v.method == "fixed2"]
            for name, budget in [(n, np.nan) for n in BASE] + [
                (a[0], a[4]) for a in OPTIONS
            ]:
                z = v[v.method == name]
                n = len(z)
                passed = z.strict_ok.sum()
                direct = z.direct.sum()
                loss = (n - passed) / n if n else np.nan
                failed = n - direct
                # One modeled page per missed direct support, no simulated answer.
                credit = z.seconds.sum()
                debit = z.loc[~z.direct, "seconds"].sum()
                base = fixed.loc[fixed.direct, "seconds"].sum()
                rows.append(
                    dict(
                        node=node,
                        seq=s,
                        method=name,
                        budget=budget,
                        events=events,
                        auto=n,
                        manual=events - n,
                        correct=passed,
                        unknown=z.audit.eq("unknown").sum(),
                        wrong=z.audit.eq("wrong").sum(),
                        returns=z.audit.eq("returns").sum(),
                        strict=loss,
                        skips=z.skipped.sum(),
                        direct=direct,
                        direct_loss=failed / n if n else np.nan,
                        predicted_loss=1 - z.p.mean() if n else np.nan,
                        vs_fixed=n - len(fixed),
                        passes=bool(n > len(fixed) and loss <= 0.1),
                        risk_only=bool(n and loss <= 0.1),
                        fee_s=credit,
                        return_proxy_s=debit,
                        net_proxy_s=credit - debit,
                        expected_proxy_s=(
                            (z.p * z.seconds).sum()
                            if n and z.p.notna().all()
                            else np.nan
                        ),
                        proxy_vs_fixed_s=credit - debit - base,
                        break_even_qa_s=(credit - debit) / n if n else np.nan,
                    )
                )
    out = pd.DataFrame(rows)
    return dict(summary=out[out.seq == "total"], by_video=out[out.seq != "total"])


def upper_bound(tables):
    # Information ceiling for policies only allowed to use eligible edges.
    out = []
    for i, t in tables.items():
        tab = []
        for r in t[0]["roster"].itertuples():
            x = t[1]
            x = x[x.eligible & x.seq.eq(r.seq)]
            row = dict(node=i, seq=r.seq, events=r.events)
            for label in ["strict_ok", "direct"]:
                a = x[x[label]]
                # Bipartite maximum cardinality among supported edges (no bridge exclusion).
                from scipy.sparse import csr_matrix
                from scipy.sparse.csgraph import maximum_bipartite_matching

                if len(a):
                    j, k = [pd.factorize(a[c])[0] for c in ["old", "new"]]
                    mat = csr_matrix((np.ones(len(j)), (j, k)))
                    m = (maximum_bipartite_matching(mat, perm_type="column") >= 0).sum()
                else:
                    m = 0
                row[label] = m
                row[label + "_cap"] = min(r.events, 10 * m // 9)
            tab.append(row)
        out.extend(tab)
    return pd.DataFrame(out)


def run(base):
    data = cohorts(base)
    v = timing(base, data)
    out = archives()
    ps = []
    opportunities_ = []
    actions = []
    times = []
    vid = []
    with threadpool_limits(limits=1):
        for i, pred in nested(data):
            t, x = data[i]
            clock, h = cost_models(v, i, inputs(x))
            if h is not None:
                times.append(h)
            z = allocate(t, pred, clock)
            opportunities_.append(opportunities(t, x, pred, z, i))
            ctrl = controls(base, i, t, x, pred, clock)
            u = pd.concat([z, ctrl], ignore_index=True)
            labels = x[PAIR + LABELS]
            m = u.merge(labels, on=PAIR, validate="many_to_one")
            require(
                len(m) == len(u) and not m.duplicated(["method", *EVENT]).any(),
                "Missing or duplicate actions",
            )
            actions.append(m)
            ps.append(pred.merge(labels, on=PAIR, validate="one_to_one").assign(node=i))
            vid.append(t["roster"][["seq", "events"]].assign(node=i))
    out.update(diagnostics(pd.concat(ps, ignore_index=True)))
    out.update(
        summarize_events(
            pd.concat(actions, ignore_index=True), pd.concat(vid, ignore_index=True)
        )
    )
    out["clocks"] = time_scores(pd.concat(times, ignore_index=True))
    out["ceilings"] = upper_bound(data)
    out["scope"] = scope(pd.concat(opportunities_, ignore_index=True))
    return out


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    res = run(a.base)
    print(
        res["summary"]
        .query("node=='all'")[
            ["method", "auto", "strict", "direct", "manual", "proxy_vs_fixed_s"]
        ]
        .round(3)
        .to_string(index=False)
    )
    write(res, a.out)
