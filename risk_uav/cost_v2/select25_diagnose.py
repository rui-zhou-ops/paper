"""25L. Selection transport, coherence and fixed-decision sensitivity."""

from argparse import ArgumentParser
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import mean

from capacity import read, write_new
from select25_opt import ARMS, spec


def contrasts(summary):
    out = []
    for node in ("all", "19", "20", "21", "22"):
        group = {
            r["method"]: r
            for r in summary
            if r["node"] == node and r["method"] not in ("RSI", "RSPH")
        }
        for k in (1, 2):
            for terms in combinations("RSPG", k):
                scores = defaultdict(list)
                for base in group:
                    if set(base) & set(terms):
                        continue
                    for name in ("auto", "failed", "direct", "unknown", "skip"):
                        val = 0
                        for j in range(k + 1):
                            for subset in combinations(terms, j):
                                key = (
                                    "".join(
                                        c for c in "RSPG" if c in base or c in subset
                                    )
                                    or "base"
                                )
                                val += (-1) ** (k - j) * int(group[key][name])
                        scores[name].append(val)
                out.append(
                    dict(
                        node=node,
                        terms="".join(terms),
                        pairs=len(scores["auto"]),
                        **{m: mean(x) for m, x in scores.items()},
                        decreases=sum(j < 0 for j in scores["auto"]),
                        increases=sum(j > 0 for j in scores["auto"]),
                    )
                )
    return out


def sensitivity(video):
    out = []
    for m in ARMS:
        rows = [r for r in video if r["method"] == m]
        for group in ("node", "seq"):
            for key in sorted({r[group] for r in rows}):
                a = [r for r in rows if r[group] != key]
                n, f, x = [
                    sum(int(r[k]) for r in a) for k in ("auto", "failed", "fixed")
                ]
                out.append(
                    {
                        "method": m,
                        "removed": group,
                        "key": key,
                        "auto": n,
                        "failed": f,
                        "fixed": x,
                        "risk_pass": int(n > 0 and 10 * f <= n),
                        "joint": int(n > x and 10 * f <= n),
                    }
                )
    return out


def coherence(k, run):
    from scipy.special import expit

    from select25_eval import groups, inputs

    v, s, mask = inputs(k, run)
    out = []
    for node, d in groups(v):
        for arm in ARMS:
            m, _ = spec(arm)
            p = expit(s.loc[d.index, m])
            q = s.loc[d.index, "q"]
            for stage, use in (
                ("all", p >= 0),
                ("high", p >= 0.9),
                ("selected", mask.loc[d.index, arm]),
            ):
                u = d[use]
                actual = u.audit.eq("unknown")
                deficit = (p[use] - q[use]).clip(lower=0)
                out.append(
                    {
                        "method": arm,
                        "node": node,
                        "stage": stage,
                        "n": len(u),
                        "direct": u.direct.sum(),
                        "unknown": actual.sum(),
                        "inverted": (deficit > 0).sum(),
                        "excess": round(float(deficit.sum()), 10),
                        "sum_expected_unknown": round(float((1 - q[use]).sum()), 10),
                        "sum_expected_direct": round(float(p[use].sum()), 10),
                    }
                )
    return out


def transfer(folder):
    train = read(folder / "calibrators.csv")
    outer = {
        (r["model"], r["node"], r["stage"]): r for r in read(folder / "selection.csv")
    }
    out = []
    for r in train:
        node, m = r["held"], r["model"]
        initial, after, last = [
            outer[m, node, key] for key in ("initial", "repriced", "selected")
        ]
        n = int(initial["auto"])
        out.append(
            {
                "node": node,
                "model": m,
                "train_n": r["train_selected"],
                "train_non_direct": int(r["train_selected"]) - int(r["train_direct"]),
                "outer_n": n,
                "outer_non_direct": n - int(initial["direct"]),
                "before": initial["predicted_loss"],
                "after": after["predicted_loss"],
                "brier_change": round(
                    float(after["brier"]) - float(initial["brier"]), 9
                )
                if n
                else "",
                "remaining": last["auto"],
            }
        )
    return out


def public(folder):
    return {
        "contrasts": contrasts(read(folder / "summary.csv")),
        "sensitivity": sensitivity(read(folder / "video.csv")),
        "transfer": transfer(folder),
    }


if __name__ == "__main__":
    p = ArgumentParser()
    for key in ("run", "k"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    folder = args.run / "report"
    write_new(
        folder / "diagnostics",
        dict(**public(folder), coherence=coherence(args.k, args.run)),
    )
