"""Score previously specified road hypotheses on historical, intact candidate sets."""

import argparse
from pathlib import Path
from road_register import roster
from road_scores import sealed
from road_rules import RULES, SHIFTS, np, pd
from attributes_eval import held_reference, require, PAIR, EVENT, write

FIELDS = ["correct", "wrong", "unknown", "returns"]


def count(data, prefix=""):
    return {prefix + k: int(data.eq(k).sum()) for k in FIELDS}


def best(d, rule=None):
    base = d.score.to_numpy()
    if rule:
        code = d[rule].to_numpy()
        base = np.where(
            code < 0, 0.25 * base, np.where(code > 0, 1 - 0.25 * (1 - base), base)
        )
    return (
        d.assign(value=base)
        .sort_values(
            [*EVENT, "value", "old"], ascending=[True, True, True, False, True]
        )
        .drop_duplicates(EVENT)
        .set_index(EVENT)
    )


def evaluate(d, events, methods):
    old = best(d)
    n = events - len(old)
    require(n >= 0, "Missing events")
    rank = [
        dict(
            rule="original",
            events=events,
            empty=n,
            changed=0,
            gained=0,
            lost=0,
            **count(old.audit),
        )
    ]
    screens = []
    labels = d.audit.eq("correct")
    for method in methods:
        new = best(d, method)
        require(new.index.equals(old.index), "Lost event")
        yes = old.audit.eq("correct")
        now = new.audit.eq("correct")
        rank.append(
            dict(
                rule=method,
                events=events,
                empty=n,
                changed=(new.old != old.old).sum(),
                gained=(now & ~yes).sum(),
                lost=(~now & yes).sum(),
                **count(new.audit),
            )
        )
        stop = d[method].lt(0)
        total = d.loc[~stop].groupby(EVENT).size()
        screens.append(
            dict(
                rule=method,
                edges=len(d),
                conflict=stop.sum(),
                support=d[method].gt(0).sum(),
                **count(d.loc[stop, "audit"], "held_"),
                **count(d.loc[d[method].gt(0), "audit"], "support_"),
                had_correct=d[labels].groupby(EVENT).ngroups,
                lost_events=d[labels].groupby(EVENT).ngroups
                - d[labels & ~stop].groupby(EVENT).ngroups,
                newly_empty=len(old) - len(total),
                extra_saved=len(d) - len(old) - (len(d) - stop.sum() - len(total)),
            )
        )
    return rank, screens


def automatic(d, decisions, events):
    results = []
    for k in ("fixed2", "score"):
        old = decisions[decisions.method.eq(k)]
        joined = old.merge(d, on=PAIR, validate="one_to_one")
        require(
            len(old) == len(joined) and not old.duplicated(EVENT).any(),
            "Decision mismatch",
        )
        for m in ("original", "all"):
            v = joined if m == "original" else joined[joined[m].ge(0)]
            results.append(
                dict(
                    method=k,
                    rule=m,
                    events=events,
                    auto=len(v),
                    manual=events - len(v),
                    returned=len(old) - len(v),
                    **count(v.audit),
                    strict=1 - v.audit.eq("correct").mean() if len(v) else np.nan,
                )
            )
    return results


def inputs(root, archive):
    refs = []
    auto = []
    pools = []
    attr = None
    for node, rr in roster().groupby("node"):
        t = sealed(root, node)
        video = dict(zip(rr.seq, rr.frames))
        refs.append(held_reference(rr, root / f"node{node}/front", archive, video))
        auto.append(t["automatic"][t["automatic"].seq.isin(video)])
        pools.append(t["pool"][t["pool"].seq.isin(video)])
        if node == 16:
            attr = t["attributes"][PAIR + ["conflict", "fusion_p"]]
    require(attr is not None, "Missing node 16 reference decisions")
    ref = pd.concat(refs, ignore_index=True).merge(
        attr, on=PAIR, how="left", validate="one_to_one"
    )
    return ref, pd.concat(auto, ignore_index=True), pd.concat(pools, ignore_index=True)


def run(root, archive, choices):
    coverage = pd.read_csv(choices / "coverage.csv")
    v = pd.read_csv(choices / "roads.csv", float_precision="round_trip")
    refs, auto, pools = inputs(root, archive)
    require(
        set(v["shift"]) == set(SHIFTS) and len(v) == len(SHIFTS) * len(refs),
        "Bad shift count",
    )
    answers = []
    gates = []
    decisions = []
    mov = []
    for name, rows in v.groupby("shift", sort=False):
        d = rows.merge(refs, on=PAIR, validate="one_to_one")
        require(len(d) == len(refs) == len(rows), "Wrong reference set")
        top = best(d).reset_index()
        require(
            len(pools)
            == len(top)
            == len(top.merge(pools, on=PAIR, validate="one_to_one")),
            "Changed baseline",
        )
        events = int(coverage.events.sum())
        if name != "centre":
            r, s = evaluate(d, events, ["all"])
            mov.append(
                dict(
                    shift=name,
                    **r[-1],
                    **{k: z for k, z in s[0].items() if k != "rule"},
                )
            )
            continue
        maps = []
        for seq, m in d.groupby("seq"):
            maps.append(
                dict(
                    seq=seq,
                    **{k: int(m[k].sum()) for k in ["zone", "flow", "line", "div"]},
                    any_road=m[["zone", "flow", "line", "div"]].any(axis=1).sum(),
                    **count(m.audit),
                )
            )
        coverage = coverage.merge(pd.DataFrame(maps), on="seq", validate="one_to_one")
        groups = [
            ("total", d),
            ("without_M0702", d[d.seq.ne("M0702")]),
            ("node16", d[d.fusion_p.notna()]),
            *list(d.groupby("seq")),
        ]
        for seq, g in groups:
            n = int(coverage[coverage.seq.isin(g.seq.unique())].events.sum())
            a = auto[auto.seq.isin(g.seq.unique())]
            r, s = evaluate(g, n, RULES)
            if seq == "total":
                mov.append(
                    dict(
                        shift=name,
                        **r[-1],
                        **{k: z for k, z in s[-1].items() if k != "rule"},
                    )
                )
            answers.extend(dict(group=seq, **item) for item in r)
            gates.extend(dict(group=seq, **item) for item in s)
            decisions.extend(dict(group=seq, **item) for item in automatic(g, a, n))
        sub = d.loc[d.fusion_p.notna()].copy()
        sub["appearance"] = -sub.conflict.astype(int)
        sub["incremental"] = np.where((sub.appearance == 0) & (sub["all"] < 0), -1, 0)
        sub["union"] = np.minimum(sub.appearance, sub["all"].clip(upper=0))
        sub["score"] = sub.fusion_p
        n = int(coverage[coverage.seq.isin(sub.seq.unique())].events.sum())
        r, s = evaluate(sub, n, ["all", "appearance", "incremental", "union"])
        answers.extend(dict(group="node16_fusion", **item) for item in r)
        gates.extend(dict(group="node16_fusion", **item) for item in s)
        transitions = []
        new = best(d, "all")
        old = best(d)
        swap = old.old.ne(new.old)
        cross = pd.crosstab(old.audit[swap], new.audit[swap])
        for k in FIELDS:
            transitions.append(
                dict(
                    before=k,
                    **{
                        a: (
                            int(cross.loc[k, a])
                            if k in cross.index and a in cross
                            else 0
                        )
                        for a in FIELDS
                    },
                )
            )
    return dict(
        coverage=coverage,
        ranking=pd.DataFrame(answers),
        screen=pd.DataFrame(gates),
        automatic=pd.DataFrame(decisions),
        shifts=pd.DataFrame(mov),
        transitions=pd.DataFrame(transitions),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "toolkit-zip", "choices", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    write(run(a.root, a.toolkit_zip, a.choices), a.out)
