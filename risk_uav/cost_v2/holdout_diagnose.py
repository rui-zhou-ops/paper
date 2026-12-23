"""Post-lock descriptive checks. No change to references, cutoffs, allocation or predictions."""

from argparse import ArgumentParser
from pathlib import Path
from holdout_eval import (
    scored,
    trial,
    assess,
    enhance,
    Checked,
    PAIR,
    require,
    pd,
    write,
)
from holdout_trial import pool
from netcost_scope import depth


def more_evidence(base, t):
    ref, _, _, dup, _ = assess(base, t, base, open_checked=Checked)
    a, _ = enhance(base, t, ref, dup, open_checked=Checked)
    links = a[a.role == "link"].rename(columns={"i": "new", "j": "old"})
    return links[["seq", "new", "old", "original", "window", "enhanced"]]


def diagnose(base):
    t, pred, x = scored(base)
    links = more_evidence(base, t)
    choices = pd.concat(
        [
            t["automatic"].query("method in ['fixed2','score','fixed_volume']"),
            pred["choices"].query("method in ['raw','count','net']"),
        ],
        ignore_index=True,
    )
    u = choices.merge(links, on=["seq", "new", "old"], validate="many_to_one")
    require(len(u) == len(choices), "Lost decisions")
    rows = []
    for name, g in u.groupby("method"):
        q = g[g.original == "unknown"]
        for rule in ["window", "enhanced"]:
            rows.append(
                dict(
                    method=name,
                    rule=rule,
                    auto=len(g),
                    strict_unknown=len(q),
                    same=q[rule].eq("correct").sum(),
                    different=q[rule].eq("wrong").sum(),
                    unresolved=q[rule].eq("unknown").sum(),
                )
            )

    r = trial(base)
    sample = set(zip(r.seq, r.target))
    data = []
    index = {(s, k): z for (s, k), z in x.groupby(["seq", "new"])}
    for item in pool(t, pred):
        key = (item["seq"], item["target"])
        z = index[key]
        hit = []
        for col in ["score", "joint"]:
            ordered = z.sort_values([col, "old"], ascending=[False, True])
            require(ordered.old.tolist() == item[col], "Order mismatch")
            hit.append(int(ordered.direct.iloc[0]))
        a, b = hit
        data.append(
            dict(
                trial=key in sample,
                events=1,
                edges=len(z),
                changed=item["changed"],
                available=int(z.direct.any()),
                score=a,
                joint=b,
                gained=int(b > a),
                lost=int(b < a),
                score_defer=depth(z, "score"),
                joint_defer=depth(z, "joint"),
                known=z.audit.isin(["correct", "wrong"]).sum(),
            )
        )
    v = pd.DataFrame(data)
    require(
        v.trial.sum() == len(sample) and v.loc[v.trial, "edges"].sum() == len(r),
        "Incomplete sample",
    )
    counts = []
    for label, g in [("pool", v), ("trial", v[v.trial]), ("other", v[~v.trial])]:
        counts.append(dict(subset=label, **g.drop(columns="trial").sum().to_dict()))
    return dict(followup=pd.DataFrame(rows), opportunity=pd.DataFrame(counts))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    write(diagnose(args.base), args.out)
