"""External assessment. The supplemental reference never enters automatic selection."""

from argparse import ArgumentParser
from pathlib import Path
from multiframe_freeze import frozen, read_queue, require, pd
from multiframe_reference import enhance, summaries
from multiframe_source import Checked
from unify_eval import assess, write
from reliability_eval import evaluate as original
from reliability_fusion import evaluate as fusion


def layered(t, queue, a):
    key = ["role", "seq", "i", "j"]
    d = queue["allocation"].merge(a, on=key, validate="many_to_one")
    require(len(d) == len(queue["allocation"]), "Lost labels")
    rows = []
    for (pct, m), v in d.groupby(["pct", "method"]):
        for layer, g in [("all", v), *v.groupby("layer")]:
            rows.append(
                dict(
                    pct=pct,
                    method=m,
                    layer=layer,
                    checks=len(g),
                    s=g.price.sum(),
                    strict_same=g.original.eq("correct").sum(),
                    strict_different=g.original.eq("wrong").sum(),
                    added_window=(
                        g.original.eq("unknown") & g.window.ne("unknown")
                    ).sum(),
                    added_multi=(
                        g.window.eq("unknown") & g.enhanced.ne("unknown")
                    ).sum(),
                    remaining=g.enhanced.eq("unknown").sum(),
                    returns=g.original.eq("returns").sum(),
                )
            )
    x = (
        t["automatic"]
        .rename(columns={"new": "i", "old": "j"})
        .merge(a[a.role.eq("link")], on=["seq", "i", "j"], validate="many_to_one")
    )
    require(len(x) == len(t["automatic"]), "Missing automatic")
    gaps = []
    for m, g in x.groupby("method"):
        new = g.original.eq("unknown")
        gaps.append(
            dict(
                method=m,
                auto=len(g),
                unknown=new.sum(),
                window_same=(new & g.window.eq("correct")).sum(),
                extra_same=(new & g.enhanced.eq("correct")).sum(),
                extra_different=(new & g.enhanced.eq("wrong")).sum(),
                remaining=g.enhanced.eq("unknown").sum(),
            )
        )
    return dict(
        layers=pd.DataFrame(rows), support=pd.DataFrame(gaps), quotas=queue["quotas"]
    )


def evidence(base):
    t = frozen(base)
    ref, _, _, dup, _ = assess(base, t, base, open_checked=Checked)
    return enhance(base, t, ref, dup)


def evaluate(base):
    v = original(base, snapshots=frozen, queues=read_queue, open_checked=Checked)
    v.update(fusion(base, snapshots=frozen, open_checked=Checked))
    a, checks = evidence(base)
    v.update(summaries(a, checks))
    v.update(layered(frozen(base), read_queue(base), a))
    return v


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(evaluate(a.base), a.out)
