"""25M. Derive contrasts, omissions and risk decompositions from public tables."""

from argparse import ArgumentParser
from pathlib import Path
from statistics import mean

from capacity import read, write_new
from motion25_audit import controls
from nest25_core import ARMS


def contrasts(summary):
    pairs = [
        ("P-A", [(a, "P" + a[1:]) for a in ARMS if a.startswith("A")]),
        ("C-A", [(a, "C" + a[1:]) for a in ARMS if a.startswith("A")]),
        ("C-P", [(a, "C" + a[1:]) for a in ARMS if a.startswith("P")]),
        ("S", [(a, a[0] + "S" + a[1:]) for a in ARMS if "S" not in a]),
        ("T", [(a, a + "T") for a in ARMS if "T" not in a]),
    ]
    for node in sorted({r["node"] for r in summary}):
        t = {r["method"]: r for r in summary if r["node"] == node}
        for name, combo in pairs:
            fields = ("auto", "failed", "direct", "unknown", "skip")
            effects = {
                k: [int(t[b][k]) - int(t[a][k]) for a, b in combo] for k in fields
            }
            yield dict(
                node=node,
                effect=name,
                pairs=len(combo),
                **{k: mean(v) for k, v in effects.items()},
                decreases=sum(x < 0 for x in effects["auto"]),
                increases=sum(x > 0 for x in effects["auto"]),
            )


def omissions(video):
    old = controls()
    for a in ARMS:
        block = [r for r in video if r["method"] == a]
        for key in ("node", "seq"):
            for val in sorted({r[key] for r in block}):
                rows = [r for r in block if r[key] != val]
                n, f, base = [
                    sum(int(r[col]) for r in rows)
                    for col in ("auto", "failed", "fixed")
                ]
                count = sum(int(old[r["seq"]]["auto"]) for r in rows)
                yield {
                    "method": a,
                    "removed": key,
                    "omitted": val,
                    "auto": n,
                    "failed": f,
                    "vs_count": n - count,
                    "vs_fixed": n - base,
                    "risk_ok": int(n > 0 and 10 * f <= n),
                    "joint": int(n > base and 10 * f <= n),
                }


def risk_parts(d):
    for r in d:
        if r["method"][0] == "A":
            continue
        n = int(r["auto"])
        u = float(r["forecast_unknown"])
        y = float(r["forecast_strict"])
        w = n - float(r["expected_direct"])
        yield {
            "node": r["node"],
            "method": r["method"],
            "subset": r["subset"],
            "n": n,
            "pred_unknown": round(u, 8),
            "pred_other": round(y - u, 8),
            "pred_skip": round(w - y, 8),
            "unknown": int(r["unknown"]),
            "other": int(r["wrong"]) + int(r["returns"]),
            "skip": int(r["skip"]),
        }


def derive(folder):
    return {
        "contrasts": list(contrasts(read(folder / "summary.csv"))),
        "omissions": list(omissions(read(folder / "video.csv"))),
        "risk_parts": list(risk_parts(read(folder / "diagnostics.csv"))),
    }


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, required=True)
    r = p.parse_args().report
    write_new(r / "analysis", derive(r))
