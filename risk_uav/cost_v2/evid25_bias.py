"""25N. Descriptive reference-side analysis. Never used by fit or freeze."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path

import pandas as pd

from capacity import check
from evid25_core import ARMS
from evid25_eval import inputs
from scene25_eval import save
from scene25_evidence import REASONS
from select25_eval import groups
from select25_fit import source


def attach(v, e):
    out = v.copy()
    for h, side, field in [(0, "o", "old"), (1, "n", "new")]:
        reason = e[e["head"].eq(h)].set_index(["seq", "track"]).reason
        idx = pd.MultiIndex.from_frame(v[["seq", field]])
        val = reason.loc[idx].set_axis(v.index)
        check(val.eq("ok").equals(v[side + "_ok"]), "Reason mismatch")
        out[side + "_reason"] = val
    return out


def cell(z, s, a):
    q = s.loc[z.index, a + "_known"]
    p = s.loc[z.index, a + "_direct"]
    y = s.loc[z.index, a + "_same"]
    return {
        "n": len(z),
        "videos": z.seq.nunique(),
        "unknown": (~(z.o_ok & z.n_ok)).sum(),
        "strict_failed": (~z.strict_ok).sum(),
        "skip": z.skipped.sum(),
        "direct": z.direct.sum(),
        "pred_unknown": (1 - q).sum(),
        "pred_strict": (1 - y).sum(),
        "pred_direct": p.sum(),
        "known_below90": (q < 0.9).sum(),
        "direct_below90": (p < 0.9).sum(),
    }


def explain(g, s, a):
    d = cell(g, s, a)
    d["old_only"] = (~g.o_ok & g.n_ok).sum()
    d["new_only"] = (g.o_ok & ~g.n_ok).sum()
    d["both"] = (~g.o_ok & ~g.n_ok).sum()
    for reason in REASONS:
        if reason != "ok":
            d[reason] = g.o_reason.eq(reason).sum() + g.n_reason.eq(reason).sum()
    return d


def bias(v, s, u, anchors):
    rows = defaultdict(list)
    for node, d in groups(v):
        i = d.index
        flags = {
            "border": d.boundary < 0.25,
            "weak": d.weak < 0.5,
            "compete": d.in_degree > 1,
            "either": (d.boundary < 0.25) | (d.weak < 0.5),
        }
        for a in ARMS:
            high = s.loc[i, a + "_direct"].ge(0.9)
            selected = u.loc[i, a]
            raw = "UE" if "E" in a else "U"
            initial = s.loc[i, raw + "_direct"].ge(0.9)
            old = anchors["M_P"].loc[i]
            pools = {
                "high": high,
                "high_in": high & selected,
                "budget_in": ~high & selected,
                "high_out": high & ~selected,
                "selected": selected,
                "raw_lost": initial & ~high,
                "raw_gained": ~initial & high,
                "P_lost": old & ~selected,
                "P_kept": old & selected,
                "P_added": selected & ~old,
                "anchor_below": anchors["M_AST"].loc[i] & ~high,
                "anchor_high": anchors["M_AST"].loc[i] & high,
            }
            for name, mask in pools.items():
                rows["sources"].append(
                    dict(node=node, method=a, subset=name, **explain(d[mask], s, a))
                )
            if a not in ("B", "U", "UE", "E", "ER", "R", "ERW"):
                continue
            for key, subset in (
                ("selected", selected),
                ("high", high),
                ("raw_high", initial),
                ("M_high", anchors["M_high"].loc[i]),
                ("M_AST", anchors["M_AST"].loc[i]),
            ):
                for label, flag in flags.items():
                    for yes in (0, 1):
                        g = d[subset & flag.eq(bool(yes))]
                        rows["strata"].append(
                            dict(
                                node=node,
                                method=a,
                                subset=key,
                                signal=label,
                                flag=yes,
                                **cell(g, s, a),
                            )
                        )
    return rows


def compare_sets(v, s, u):
    rows = []
    for node, d in groups(v):
        for a, b in (
            ("U", "B"),
            ("UE", "E"),
            ("B", "E"),
            ("B", "R"),
            ("E", "ER"),
            ("ER", "ERW"),
            ("B", "ERW"),
        ):
            # 2x2 decomposition of signed direct-support calibration error.
            for policy in (a, b):
                chosen = d[u.loc[d.index, policy]]
                for score in (a, b):
                    rows.append(
                        dict(
                            node=node,
                            before=a,
                            after=b,
                            chosen=policy,
                            score=score,
                            **cell(chosen, s, score),
                        )
                    )
    return rows


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("k", "m", "run"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    v, s, u, anchors = inputs(args.k, args.m, args.run)
    rows = bias(attach(v, source(args.k, "endpoints")), s, u, anchors)
    rows["cross"] = compare_sets(v, s, u)
    save(rows, args.run / "report/bias")
