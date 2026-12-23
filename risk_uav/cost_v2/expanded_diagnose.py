"""After-lock descriptions of opportunity and support, with unchanged primary results."""

from argparse import ArgumentParser
from pathlib import Path

from expanded_eval import scored, trial, require, pd, write
from expanded_reference import extend_reference
from expanded_trial import possible
from holdout_trial import pool
from netcost_scope import depth


def diagnose(base):
    t, p, x = scored(base)
    v = trial(base)
    selected = set(zip(v.seq, v.target))
    index = {(s, k): u for (s, k), u in x.groupby(["seq", "new"])}
    rows = []
    for g in pool(t, p):
        key = g["seq"], g["target"]
        z = index[key]
        u = z.set_index("old").direct
        a = bool(u[g["score"][0]])
        b = bool(u[g["joint"][0]])
        rows.append(
            dict(
                chosen=key in selected,
                priority=possible(g),
                events=1,
                edges=len(z),
                available=int(u.any()),
                changed=g["changed"],
                score=int(a),
                joint=int(b),
                gained=int(b and not a),
                lost=int(a and not b),
                score_defer=depth(z, "score"),
                joint_defer=depth(z, "joint"),
            )
        )
    raw = pd.DataFrame(rows)
    require(raw.chosen.sum() == len(selected), "Missing sample")
    summary = []
    for name, part in [("pool", raw), ("trial", raw[raw.chosen])]:
        for label, z in [
            ("all", part),
            ("priority", part[part.priority]),
            ("other", part[~part.priority]),
        ]:
            summary.append(
                dict(
                    subset=name,
                    layer=label,
                    **z.drop(columns=["chosen", "priority"]).sum().to_dict()
                )
            )
    links, _ = extend_reference(base, t)
    a = pd.concat(
        [
            t["automatic"].query("method in ['fixed2','score','fixed_volume']"),
            p["choices"].query("method in ['raw','count','net']"),
        ],
        ignore_index=True,
    )
    d = a.merge(links, on=["seq", "new", "old"], validate="many_to_one")
    require(len(d) == len(a), "Incomplete reference join")
    evidence = []
    for name, z in d.groupby("method"):
        h = z[z.original == "unknown"]
        for col in ["window", "enhanced", "limited"]:
            evidence.append(
                dict(
                    method=name,
                    rule=col,
                    auto=len(z),
                    strict_unknown=len(h),
                    same=h[col].eq("correct").sum(),
                    different=h[col].eq("wrong").sum(),
                    unresolved=h[col].eq("unknown").sum(),
                )
            )
    return dict(opportunity=pd.DataFrame(summary), followup=pd.DataFrame(evidence))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for key in ["base", "out"]:
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    write(diagnose(a.base), a.out)
