"""Post-score diagnostics on dependency, failure modes and a previously scored cohort."""

from argparse import ArgumentParser
from pathlib import Path
from multiframe_reference import enhance, Evidence, extend, summaries
from multiframe_source import Checked
from multiframe_freeze import frozen, require, np, pd
from reliability_freeze import frozen as prior
from reliability_source import Checked as Before
from unify_eval import assess, write, overlap


def history(base):
    out = []
    endpoints = []
    failure = []
    for node, root, loader, reader in [
        (19, base.parent / "node19", prior, Before),
        (20, base, frozen, Checked),
    ]:
        t = loader(root)
        ref, _, _, dup, _ = assess(root, t, root, open_checked=reader)
        d, c = enhance(root, t, ref, dup, open_checked=reader)
        g = d[d.role.eq("link")].copy()
        g["new"] = g.window.eq("unknown") & g.enhanced.ne("unknown")
        for k, x in [("all", g), *g.groupby("length")]:
            hit = x[x.new]
            out.append(
                dict(
                    node=node,
                    length=k,
                    links=len(x),
                    heads=x.groupby(["seq", "i"]).ngroups,
                    original=x.original.isin(["correct", "wrong"]).sum(),
                    window=x.window.isin(["correct", "wrong"]).sum(),
                    extra=len(hit),
                    extra_same=hit.enhanced.eq("correct").sum(),
                    extra_different=hit.enhanced.eq("wrong").sum(),
                    affected_heads=hit.groupby(["seq", "i"]).ngroups,
                    affected_tails=hit.groupby(["seq", "j"]).ngroups,
                    videos=hit.seq.nunique(),
                    unresolved=x.enhanced.eq("unknown").sum(),
                )
            )
        if node == 19:
            hidden = c.groupby("side", as_index=False).sum(numeric_only=True)
        with reader(root) as z:
            for r in t["roster"].itertuples():
                s = r.seq
                scene = Evidence(root, z, r)
                by = scene.by
                links = g[g.seq == s]
                for side, col in (("head", "i"), ("tail", "j")):
                    for k, v in links.groupby(col):
                        if len(by[k]) > 4:
                            continue
                        frames = sorted(by[k])
                        votes = [scene.votes(k, f) for f in frames]
                        matches = [x for x in votes if x[2] >= 0.5]
                        state = scene.certify(k, frames)[1]
                        endpoints.append(
                            dict(
                                node=node,
                                side=side,
                                n=len(frames),
                                endpoints=1,
                                relations=len(v),
                                any_match=int(len(matches) > 0),
                                all_match=int(len(matches) == len(votes)),
                                standalone=int(state == "outside"),
                                contributed=int(v.new.any()),
                                strict_supported=int(
                                    extend(by, scene.owners, k, side == "head")[0]
                                    is not None
                                ),
                            )
                        )
                a = t["actions"]
                changed = a[a.seq.eq(s) & a.action.ne("hold")]
                lookup = d[(d.seq == s) & d.role.eq("overlap")].set_index(["i", "j"])
                meta = t["boxes"].query("seq==@s").set_index(["track", "t"])
                for act in changed.itertuples():
                    f, i, j = act.t, act.a, act.b
                    current = [scene.owners.get((f, k)) for k in (i, j)]
                    assigned = len(set(current) - {None})
                    u, v = meta.loc[i, f], meta.loc[j, f]

                    def disagree(col):
                        return u[col] >= 0 and v[col] >= 0 and u[col] != v[col]

                    failure.append(
                        dict(
                            node=node,
                            operations=1,
                            unresolved=int(lookup.loc[(i, j), "enhanced"] == "unknown"),
                            two_owners=int(assigned == 2),
                            one_owner=int(assigned == 1),
                            different_detector=int(disagree("det_id")),
                            different_byte=int(disagree("byte_id")),
                            no_byte=int(min(u.byte_id, v.byte_id) < 0),
                            close=int(overlap(by[i][f], by[j][f]) >= 0.65),
                        )
                    )
    return dict(
        transfer=pd.DataFrame(out),
        short_endpoints=pd.DataFrame(endpoints)
        .groupby(["node", "side", "n"], as_index=False)
        .sum(),
        previous_masked=hidden,
        changed=pd.DataFrame(failure).groupby("node", as_index=False).sum(),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("base", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    write(history(a.base), a.out)
