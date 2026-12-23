"""Blind score joins, risk/structure accounting and matched-volume contrasts."""

from argparse import ArgumentParser
from pathlib import Path
from proximal_model import VARIANTS, METHODS, load, MAIN
from proximal_history import (
    KEY,
    PAIR,
    EVENT,
    best,
    labels,
    funnel,
    OLD,
    require,
    pd,
    np,
    write,
)
from proximal_freeze import PUBLIC, Checked, read_locked, frozen
from sklearn.metrics import average_precision_score


def joined(base, i):
    t, x, a = load(base, i)
    read_locked(base / f"evidence{i}", PUBLIC / f"evidence{i}")
    pred = read_locked(base / "pred" / f"node{i}", PUBLIC / "pred" / f"node{i}")
    if i == 22:
        ref, anchors = labels(base, {**frozen(base), "anchors": t["anchors"]}, Checked)
        x = x.merge(ref, on=PAIR, validate="one_to_one")
        a = a.merge(anchors, on=KEY, validate="one_to_one")
    x = x.merge(pred["probs"][PAIR + list(VARIANTS)], on=PAIR, validate="one_to_one")
    a = a.merge(pred["loc"], on=KEY, validate="one_to_one")
    require(
        len(x) == len(t["attributes"]) and len(a) == len(t["anchors"]), "Reference join"
    )
    return t, x, a, pred["choices"]


def metrics(d, events):
    n = len(d)
    correct = d.audit.eq("correct").sum()
    return dict(
        auto=n,
        correct=correct,
        unknown=d.audit.eq("unknown").sum(),
        wrong=d.audit.eq("wrong").sum(),
        returns=d.audit.eq("returns").sum(),
        strict=(n - correct) / n if n else np.nan,
        skip=d.skipped.sum(),
        direct=d.direct.sum(),
        output=d.direct.sum() / events if events else np.nan,
    )


def keys(x):
    return set(x.set_index(PAIR).index)


def decision(t, x, choices, i):
    methods = ["fixed2", "score", *METHODS]
    old = t["automatic"].query("method in ['fixed2','score']")
    picks = pd.concat([old, choices], ignore_index=True)
    data = []
    cost = []
    ranking = []
    cuts = []
    for s, n in [
        ("total", t["roster"].events.sum()),
        *zip(t["roster"].seq, t["roster"].events),
    ]:
        d = x if s == "total" else x[x.seq == s]
        q = picks if s == "total" else picks[picks.seq == s]
        found = q.merge(
            d[PAIR + ["audit", "skipped", "direct", "multi", "eligible", "new_count"]],
            on=PAIR,
            validate="many_to_one",
        )
        require(len(q) == len(found), "Missing decisions")
        fixed = found[found.method.eq("fixed2")]
        pool = found[found.method.eq("score")]
        available = d[d.direct].groupby(EVENT).ngroups
        for m in methods:
            z = found[found.method == m]
            result = metrics(z, n)
            strict = result["strict"]
            if m in METHODS:
                require(
                    z.eligible.all()
                    and not z.duplicated(EVENT).any()
                    and not z.duplicated(["seq", "old"]).any(),
                    "Ineligible assignment",
                )
            data.append(
                dict(
                    node=i,
                    seq=s,
                    method=m,
                    events=n,
                    manual=n - len(z),
                    **result,
                    predicted=1 - z.p.mean() if len(z) and m in METHODS else np.nan,
                    direct_pool=available,
                    coverage=z.direct.sum() / available if available else np.nan,
                    vs_fixed=len(z) - len(fixed),
                    vs_score=len(z) - len(pool),
                    joint_pass=bool(
                        m != "joint_volume" and len(z) > len(fixed) and strict <= 0.10
                    ),
                    stricter_pass=bool(
                        m != "joint_volume"
                        and len(z) > len(fixed)
                        and 10 * (len(z) - z.direct.sum()) <= len(z)
                    ),
                )
            )
            if s == "total":
                for base, ref in [("fixed2", fixed), ("score", pool)]:
                    a, b = keys(z[z.direct]), keys(ref[ref.direct])
                    cost.append(
                        dict(
                            node=i,
                            model=m,
                            base=base,
                            shared=len(a & b),
                            new_direct=len(a - b),
                            lost_direct=len(b - a),
                            net=len(a) - len(b),
                            multi=z.multi.sum(),
                            multi_direct=(z.multi & z.direct).sum(),
                        )
                    )
        if s != "total":
            continue
        for level, h in [
            ("all", d),
            ("multi", d[d.multi]),
            ("single_candidate", d[~d.multi]),
        ]:
            for m in ["score", *VARIANTS]:
                top = best(h if m == "score" else h[h.eligible], m)
                eligible = h[h.eligible]
                true = eligible.direct.astype(float)
                p = eligible[m]
                ranking.append(
                    dict(
                        node=i,
                        layer=level,
                        model=m,
                        events=h.groupby(EVENT).ngroups,
                        eligible_edges=len(eligible),
                        direct_pool=h[h.direct].groupby(EVENT).ngroups,
                        **metrics(top, n),
                        brier=((true - p) ** 2).mean() if m != "score" else np.nan,
                        ap=average_precision_score(true, p) if true.sum() else np.nan,
                    )
                )
        for m in VARIANTS:
            f = d[d.eligible]
            for lo, hi in [(0, 0.5), (0.5, 0.8), (0.8, 0.9), (0.9, 0.95), (0.95, 1.01)]:
                u = f[f[m].ge(lo) & f[m].lt(hi)]
                cuts.append(
                    dict(
                        node=i,
                        model=m,
                        lower=lo,
                        n=len(u),
                        mean=u[m].mean(),
                        direct=u.direct.sum(),
                        same=u.audit.eq("correct").sum(),
                        wrong=u.audit.eq("wrong").sum(),
                        unknown=u.audit.eq("unknown").sum(),
                    )
                )
    return dict(
        decisions=pd.DataFrame(data),
        gains=pd.DataFrame(cost),
        leaders=pd.DataFrame(ranking),
        bins=pd.DataFrame(cuts),
    )


def endpoint(a, i):
    rows = []
    for side, g in a.groupby("side"):
        for level, u in [
            ("all", g),
            ("one", g[g["count"] == 1]),
            ("two", g[g["count"] == 2]),
            ("three_plus", g[g["count"] >= 3]),
        ]:
            if not len(u):
                continue
            for method in ["anchor", "match_p"]:
                p = u[method]
                y = u.matched
                rows.append(
                    dict(
                        node=i,
                        side=side,
                        length=level,
                        model=method,
                        n=len(u),
                        matched=y.sum(),
                        weak_only=u.weak_only.sum(),
                        crowded=u.crowded_ref.sum(),
                        adjacent=u.nearby_ref.sum(),
                        adjacent_matched=(u.nearby_ref & y).sum(),
                        conflict=u.nearby_conflict.sum(),
                        brier=((p - y.astype(float)) ** 2).mean(),
                        mean=p.mean(),
                        high=p.ge(0.8).sum(),
                        high_match=(p.ge(0.8) & y).sum(),
                        low=p.lt(0.2).sum(),
                        low_match=(p.lt(0.2) & y).sum(),
                    )
                )
    return pd.DataFrame(rows)


def summarize(base):
    output = []
    for i in [*OLD, 22]:
        t, x, a, choices = joined(base, i)
        v = decision(t, x, choices, i)
        v["endpoint"] = endpoint(a, i)
        v["funnel"] = funnel(t, x, i)
        output.append(v)
    return {
        key: pd.concat([t[key] for t in output], ignore_index=True) for key in output[0]
    }


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    write(summarize(a.base), a.out)
