"""Plot the held-out decision rates and supplementary coverage from aggregate tables."""

from argparse import ArgumentParser
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent / "results/expanded"
INK, MUTED, GRID = "#16344b", "#496276", "#D8E4E9"
BLUE, TEAL, RUST = "#325F91", "#007267", "#AF471C"


def draw(out):
    if out.exists():
        raise FileExistsError(out)
    v = pd.read_csv(ROOT / "analysis/summary.csv").set_index("method")
    q = pd.read_csv(ROOT / "coverage/reference.csv").query("length=='all'")
    r = pd.read_csv(ROOT / "roster.csv")
    sub = q[q.subset == "trial"].iloc[0]
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": INK,
            "xtick.color": MUTED,
            "ytick.color": INK,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            **{"axes.spines." + s: False for s in ("left", "right", "bottom", "top")},
        }
    )
    fig = plt.figure(figsize=(12, 7.9))

    def label(x, y, text, bold=False, fontsize=11, **kw):
        fig.text(
            x,
            y,
            text,
            weight="bold" if bold else "normal",
            color=INK if bold else MUTED,
            fontsize=fontsize,
            **kw,
        )

    label(0.045, 0.937, "Independent evaluation on eight longer videos", True, 19)
    label(
        0.045,
        0.89,
        f"{r.frames.sum():,} frames    /    {r.events.sum():,} trajectory breaks    /    {sub.events} review cases fixed before scoring",
    )
    label(
        0.045,
        0.813,
        "A    Automatic links under the original strict identity rule",
        True,
        13,
    )
    label(0.746, 0.751, "Automatic", ha="center")
    label(0.89, 0.751, "Manual", ha="center")
    ax = fig.add_axes([0.235, 0.532, 0.43, 0.20])
    keys = ["fixed2", "score", "fixed_volume", "raw", "net"]
    ax.set_yticks(
        range(5),
        [
            "Fixed two frames",
            "Score ranking",
            "Fixed volume",
            "Raw joint model",
            "Frozen net model",
        ],
    )
    ax.set_ylim(4.5, -0.5)
    top = max(0.16, v.loc[keys, "strict"].max() * 1.4)
    ax.set_xlim(0, top)
    ax.xaxis.set_major_formatter(PercentFormatter(1, 0))
    ax.grid(axis="x", color=GRID)
    ax.axvline(0.10, color=INK, linestyle="--")
    ax.text(0.10, -0.96, "10% target", ha="center", fontsize=9)
    for i, k in enumerate(keys):
        row = v.loc[k]
        if row.auto:
            x = row.strict
            col = RUST if x > 0.1 else TEAL
            ax.plot([0, x], [i, i], color=col, lw=2)
            ax.scatter([x], [i], color=col, s=53, zorder=4)
            ax.text(
                x + 0.025 * top,
                i,
                f"{x:.1%}",
                color=col,
                weight="bold",
                va="center",
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5),
            )
        else:
            ax.text(0.01 * top, i, "Undefined", color=MUTED, va="center")
        for u, value in [(0.746, row.auto), (0.89, row.manual)]:
            label(
                u,
                0.732 - 0.04 * (i + 0.5),
                f"{value:,}",
                k == "net",
                ha="center",
                va="center",
            )
    label(0.045, 0.447, "B    Candidate pairs with an identity reference", True, 13)
    for j, key in enumerate(["all", "trial"]):
        u = (
            q[q.subset == key]
            .set_index("rule")
            .loc[["original", "window", "enhanced", "limited"]]
        )
        x = 0.205 + j * 0.409
        lab = "All candidates" if key == "all" else "Review subset"
        label(x, 0.384, f"{lab}   /   {u.edges.iloc[0]:,} pairs", True)
        ax = fig.add_axes([x, 0.157, 0.322, 0.20])
        y = np.arange(4)
        ax.set_ylim(3.5, -0.5)
        ax.set_xlim(0, 1.20)
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
        ax.xaxis.set_major_formatter(PercentFormatter(1, 0))
        ax.set_yticks(
            y,
            (
                ["Strict", "Longer window", "Multi-frame", "Additional rule"]
                if not j
                else [""] * 4
            ),
        )
        ax.set_axisbelow(True)
        ax.grid(axis="x", color=GRID)
        ax.barh(y, u.known / u.edges, height=0.53, color=[BLUE, TEAL, TEAL, TEAL])
        for i, item in enumerate(u.itertuples()):
            ax.text(
                item.known / item.edges + 0.02,
                i,
                f"{item.known:,}  ({item.known/item.edges:.1%})",
                va="center",
                fontsize=9,
            )
    label(
        0.045,
        0.061,
        "Panel A counts unresolved references as failures. Additional evidence in panel B does not change the strict evaluation.",
        fontsize=10,
    )
    fig.savefig(out, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    draw(parser.parse_args().out)
