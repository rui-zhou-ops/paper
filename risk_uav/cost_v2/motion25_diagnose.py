"""Descriptive mechanism checks after development evaluation. Never feeds the predictor."""

from argparse import ArgumentParser
from pathlib import Path

import pandas as pd
from sklearn.metrics import roc_auc_score

from capacity import write_new
from motion25_eval import ARCHIVE, load_scores
from motion25_fit import PAIR, development, require


def diagnose(root, evidence, pred, out):
    data, v = development(root, evidence)
    scores, _ = load_scores(pred / "scores.csv")
    require(v[PAIR].equals(scores[PAIR]), "Alignment")
    history = pd.read_csv(ARCHIVE / "summary.csv")
    for i, (t, x) in data.items():
        for m in ("fixed2", "score", "fixed_volume"):
            keys = t["automatic"].query("method==@m")[PAIR]
            g = x.merge(keys, on=PAIR, validate="one_to_one")
            old = history[(history.node == str(i)) & (history.method == m)].iloc[0]
            require(
                len(g) == len(keys) == old.auto
                and g.direct.sum() == old.direct
                and g.strict_ok.sum() == old.correct
                and g.audit.eq("unknown").sum() == old.unknown,
                "Historical counts",
            )
    x = v[v.C_ok.eq(1)]
    auc = []
    for kind, alt in [
        ("all", ~x.direct),
        ("skip", x.skipped),
        ("wrong", x.audit == "wrong"),
        ("unknown", x.audit == "unknown"),
    ]:
        z = x[x.direct | alt]
        for scope, g in [("all", z), *z.groupby("seq")]:
            if g.direct.nunique() < 2:
                continue
            auc.append(
                {
                    "against": kind,
                    "seq": scope,
                    "pos": int(g.direct.sum()),
                    "neg": int((~g.direct).sum()),
                    "raw": roc_auc_score(g.direct, -g.T_worst),
                    "compensated": roc_auc_score(g.direct, -g.CT_worst),
                }
            )
    results = []
    for level, groups in [
        ("unique_count", v.groupby("R_unique")),
        ("registered", v.groupby("C_ok")),
    ]:
        for key, q in groups:
            for m in ("stack_base", "stack_CRT", "scene_RT", "scene_CRT"):
                p = scores.loc[q.index, m]
                high = q[p >= 0.9]
                results.append(
                    {
                        "feature": level,
                        "value": int(key),
                        "method": m,
                        "n": len(q),
                        "direct": int(q.direct.sum()),
                        "unknown": int(q.audit.eq("unknown").sum()),
                        "brier": float(((p - q.direct.astype(float)) ** 2).mean()),
                        "high": len(high),
                        "high_direct": int(high.direct.sum()),
                        "high_unknown": int(high.audit.eq("unknown").sum()),
                    }
                )
    write_new(out, {"separation": auc, "strata": results})


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("root", "evidence", "pred", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    diagnose(args.root, args.evidence, args.pred, args.out)
