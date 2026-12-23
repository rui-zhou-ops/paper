"""Score node 17 receipts without changing rankings or the risk target."""

import argparse
from pathlib import Path
from joint_freeze import locked, reuse, ARMS, VIDEOS, require, PAIR, EVENT, pd, np
from joint_model import MODES, VOLUMES
from attributes_eval import (
    check_automatic,
    held_reference,
    EXTRA,
    VOLUME,
    rankings,
    priorities,
    write,
    cost_seconds,
)
from paths_structure import supported, skipped


def ranking(x, n, ends, seq):
    baseline = x[x.original].set_index(EVENT)
    index = supported(ends)
    out = []
    for k in ["score", "fusion_p", "legacy_road_rank", *[m + "_p" for m in MODES]]:
        y = (
            x.sort_values([*EVENT, k, "old"], ascending=[True, True, True, False, True])
            .drop_duplicates(EVENT)
            .set_index(EVENT)
        )
        before = baseline.reindex(y.index)
        require(len(y) == len(baseline) and before.old.notna().all(), "Lost item")
        yes = y.audit.eq("correct")
        had = before.audit.eq("correct")
        skip = sum(
            skipped(r.seq, r.old, r.new, ends, index)
            for r in y[yes].reset_index().itertuples()
        )
        out.append(
            dict(
                seq=seq,
                method=k,
                events=n,
                proposed=len(y),
                empty=n - len(y),
                available=x[x.audit.eq("correct")].groupby(EVENT).ngroups,
                correct=yes.sum(),
                wrong=y.audit.eq("wrong").sum(),
                unknown=y.audit.eq("unknown").sum(),
                returns=y.audit.eq("returns").sum(),
                changed=before.old.ne(y.old).sum(),
                gained=(yes & ~had).sum(),
                lost=(~yes & had).sum(),
                skipped=skip,
                direct=yes.sum() - skip,
            )
        )
    return out


def cues(x, s):
    return [
        dict(
            seq=s,
            cue=name,
            edges=len(x),
            flagged=int(mask.sum()),
            **{
                k: int(x[mask].audit.eq(k).sum())
                for k in ["correct", "wrong", "unknown", "returns"]
            }
        )
        for name, mask in dict(
            mapped=x.anchor.gt(0),
            marked=x[["zone", "flow", "line", "div"]].any(axis=1),
            zone=x.zone,
            park_same=x.parking.gt(0),
            park_conflict=x.parking.lt(0),
            reverse=x.reverse,
            lateral=x.lateral,
            solid=x.solid,
            median=x["median"],
            roads=x.road_conflict,
            attribute=x.conflict,
            incremental=x.road_conflict & ~x.conflict,
            combined=x.road_conflict | x.conflict,
            aux_same=x.aux.gt(0),
            aux_coexist=x.aux.lt(0),
        ).items()
    ]


def work(x, n, s):
    v = x[x.manual]
    actions = n - x[~x.manual].groupby(EVENT).ngroups
    out = []
    for method in ["full", "foldable", "low"]:
        flag = v[method] if method != "full" else pd.Series(False, index=v.index)
        hidden = v[flag]
        visible = v[~flag]
        require(not (hidden.original | hidden["first"]).any(), "Hidden top")
        out.append(
            dict(
                seq=s,
                ui=method,
                manual=actions,
                with_candidates=v.groupby(EVENT).ngroups,
                no_proposal=actions - v.groupby(EVENT).ngroups,
                shown=len(visible),
                extra=len(visible) - visible.groupby(EVENT).ngroups,
                affected=hidden.groupby(EVENT).ngroups,
                hidden=len(hidden),
                **{
                    a: int(hidden.audit.eq(a).sum())
                    for a in ["correct", "wrong", "returns", "unknown"]
                },
                all_same_hidden=v[v.audit.eq("correct")].groupby(EVENT).ngroups
                - visible[visible.audit.eq("correct")].groupby(EVENT).ngroups,
                equivalent_s=actions * cost_seconds()
            )
        )
    return out


def run(base, archive, arm):
    folder = base if arm == "primary" else base / arm
    t = locked(folder / "locked", arm)
    ends = {}
    ref = held_reference(t["roster"], folder / "front", archive, VIDEOS, endpoints=ends)
    attr = t["attributes"]
    x = attr.merge(ref, on=PAIR, validate="one_to_one")
    require(len(x) == len(attr) == len(ref), "Wrong pairs")
    a, b, p = check_automatic(
        t,
        ref,
        ends,
        extra=(*EXTRA, *MODES, *VOLUMES),
        volume=(*VOLUME, *VOLUMES),
        custom=MODES,
    )
    q, _ = priorities(t, ref, ends)
    rank = []
    gates = []
    cost = []
    for s, v in [("total", x), *list(x.groupby("seq"))]:
        n = t["roster"].loc[t["roster"].seq.isin(v.seq), "events"].sum()
        rank.extend(ranking(v, n, ends, s))
        gates.extend(cues(v, s))
        cost.extend(work(v, n, s))
    choices = t["reuse"]
    used = choices[choices.chosen.eq(True)]
    prices = pd.DataFrame(
        [
            dict(
                possible=len(choices),
                selected=len(used),
                comparisons=used.degree.sum(),
                screen_s=used.seconds.sum(),
                expected_net_s=used.expected_s.sum(),
                assumed_other_share=90 / 498,
            )
        ]
    )
    return dict(
        automatic=a,
        auto_by_video=b,
        legacy14_priority=p,
        legacy15_priority=q,
        attribute_ranking=rankings(t, x),
        ranking=pd.DataFrame(rank),
        cues=pd.DataFrame(gates),
        displays=pd.DataFrame(cost),
        reuse_model=prices,
        registration=t["registration"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("base", "toolkit-zip", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    for arm in ARMS:
        results = run(a.base, a.toolkit_zip, arm)
        write(results, a.out / arm)
        print(
            arm,
            results["automatic"]
            .query(
                "method in ['joint','fixed2','score','fusion','no_road','combined','path']"
            )[["method", "auto", "manual", "correct", "wrong", "unknown", "strict"]]
            .to_string(index=False),
        )
