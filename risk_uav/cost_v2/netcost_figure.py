"""Public aggregate development figure. No review images or participant records."""

from argparse import ArgumentParser
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import PercentFormatter
import pandas as pd
import numpy as np

ROOT = Path(__file__).parent / "results/netcost/analysis"


def read(name):
    return pd.read_csv(ROOT / (name + ".csv"))


def draw(out):
    if out.exists():
        raise FileExistsError(out)
    ink = "#18354a"
    teal = "#00786b"
    terra = "#ac451b"
    line = "#cddce1"
    muted = "#4b6376"
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": ink,
            "axes.labelcolor": ink,
            "font.size": 10,
            "xtick.color": muted,
            "ytick.color": ink,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
        }
    )
    fig = plt.figure(figsize=(14.4, 7.9))
    fig.text(
        0.055,
        0.925,
        "Calibrating automatic links across scenes",
        fontsize=20,
        weight="bold",
    )
    fig.text(
        0.055,
        0.876,
        "NODE 23     /     Development replay    •    4 held-out batches in turn    •    24 videos    •    2,181 events",
        fontsize=11,
        color=muted,
    )
    a = fig.add_axes([0.072, 0.20, 0.47, 0.55])
    fig.text(
        0.055,
        0.787,
        "A    Workload and observed strict risk",
        weight="bold",
        fontsize=13,
    )
    s = read("summary").query("node=='all'").set_index("method")
    base = s.loc["fixed2"]
    a.set_xlim(0, 467)
    a.set_ylim(0, 0.36)
    a.set_xticks([0, 100, 200, 264, 350, 450])
    a.set_yticks(np.arange(0, 0.36, 0.05))
    a.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    a.grid(axis="y", color=line, alpha=0.7, zorder=0)
    a.add_patch(
        Rectangle((base.auto, 0), 467 - base.auto, 0.1, facecolor="#d8eee6", zorder=-1)
    )
    a.axhline(0.10, lw=1, color=teal, ls="--")
    a.axvline(base.auto, lw=1, color=muted, ls=":")
    a.text(
        365, 0.055, "Joint target", color=teal, weight="bold", ha="center", fontsize=11
    )
    a.text(365, 0.032, "No tested policy here", color=teal, ha="center", fontsize=9)
    arm = (
        s.loc[[k for k in s.index if k.startswith("frontier")] + ["net"]]
        .sort_values("budget")
        .query("auto>0")
    )
    a.plot(arm.auto, arm.strict, "o-", lw=1.7, color="#86a9b6", markersize=5, zorder=2)
    for k, title, dx, dy, c in [
        ("fixed2", "Fixed two-frame", -116, 8, ink),
        ("score", "Simple score", -6, 11, ink),
        ("raw", "Uncalibrated", -66, 10, terra),
        ("platt", "Platt", -20, -15, muted),
        ("net", "Net objective   7 / 86", 9, -13, teal),
    ]:
        r = s.loc[k]
        a.scatter(r.auto, r.strict, c=c, s=76, edgecolor="white", zorder=4)
        a.annotate(
            title,
            (r.auto, r.strict),
            xytext=(dx, dy),
            textcoords="offset points",
            color=c,
            fontsize=9.5,
            weight="bold",
        )
    a.set_xlabel("Automatic suggestions  (more means fewer manual events)", labelpad=13)
    fig.text(0.591, 0.787, "B    Net objective by video", weight="bold", fontsize=13)
    b = fig.add_axes([0.62, 0.49, 0.30, 0.255])
    v = (
        read("by_video")
        .query("method=='net' and auto>0")
        .sort_values("strict", ascending=False)
    )
    y = np.arange(len(v))
    b.invert_yaxis()
    b.set_xlim(0, 0.81)
    b.set_yticks(y, [str(int(k[3:10])) for k in v.seq])
    b.set_xticks([0, 0.1, 0.3, 0.5, 0.7])
    b.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    b.axvline(0.10, color=teal, ls="--", lw=1)
    b.grid(axis="x", color=line, alpha=0.6)
    for j, r in enumerate(v.itertuples()):
        c = terra if r.strict > 0.1 else teal
        b.plot([0, r.strict], [j, j], color=c, lw=3)
        b.scatter(r.strict, j, color=c, s=35, zorder=5, clip_on=False)
        b.text(
            max(0.122, r.strict + 0.032),
            j,
            f"{r.auto-r.correct}/{r.auto}",
            va="center",
            fontsize=9,
        )
    fig.text(
        0.592,
        0.414,
        "17 videos had no automatic suggestions. Their risk is undefined.",
        color=muted,
        fontsize=9.5,
    )
    fig.text(
        0.591,
        0.346,
        "C    First choices and earlier candidates",
        weight="bold",
        fontsize=13,
    )
    u = (
        read("scope")
        .query("node=='all' and queue=='both_manual' and width=='2to4'")
        .iloc[0]
    )
    fig.text(
        0.592,
        0.299,
        "661 shared manual events with 2–4 eligible candidates",
        color=muted,
        fontsize=10,
    )
    for j, (label, key) in enumerate(
        [("Original score", "score"), ("Competition", "raw")]
    ):
        y = 0.215 - 0.046 * j
        fig.text(0.592, y, label, weight="bold", color=ink if not j else teal)
        for x, col in [(0.797, "hit"), (0.92, "defer")]:
            fig.text(
                x,
                y,
                str(int(u[key + "_" + col])),
                ha="right",
                weight="bold",
                color=ink if not j else teal,
            )
    fig.text(0.797, 0.253, "Direct first", ha="right", fontsize=9, color=muted)
    fig.text(0.92, 0.253, "Deferrable", ha="right", fontsize=9, color=muted)
    fig.text(
        0.055,
        0.064,
        "A    Line varies the predicted budget, with the observed target fixed at 10%.      B    Counts include unresolved links.      C    Reference-based opportunities before full QA.",
        fontsize=9.2,
        color=muted,
    )
    fig.savefig(out, dpi=155, bbox_inches="tight", pad_inches=0.34)
    plt.close(fig)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    draw(p.parse_args().out)
