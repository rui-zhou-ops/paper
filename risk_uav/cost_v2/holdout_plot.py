"""Aggregate figure from public node 24 tables only."""

from argparse import ArgumentParser
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from matplotlib.lines import Line2D
import pandas as pd

ROOT = Path(__file__).parent / "results/holdout"
INK, GRAY, LINE = "#152F45", "#46617A", "#DCE6EB"
TEAL, RUST, BLUE = "#047769", "#B04118", "#3866A3"


def draw(out):
    if out.exists():
        raise FileExistsError(out)
    s = pd.read_csv(ROOT / "analysis/summary.csv").set_index("method")
    v = pd.read_csv(ROOT / "analysis/by_video.csv")
    q = pd.read_csv(ROOT / "diagnostics/opportunity.csv").set_index("subset")
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": GRAY,
            "xtick.color": GRAY,
            "ytick.color": INK,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            **{
                "axes.spines." + side: False
                for side in ("left", "right", "top", "bottom")
            },
        }
    )
    fig = plt.figure(figsize=(12, 7.6), facecolor="white")

    def title(x, y, text):
        fig.text(x, y, text, weight="bold", fontsize=12)

    fig.text(
        0.045,
        0.934,
        "Frozen model on five held-out VisDrone videos",
        weight="bold",
        fontsize=19,
    )
    fig.text(
        0.045,
        0.893,
        "649 trajectory breaks   /   1,753 candidate links   /   Strict failures include unresolved references",
        fontsize=11,
        color=GRAY,
    )
    title(0.045, 0.814, "A    Automatic links and strict failure rate")
    ax = fig.add_axes([0.19, 0.536, 0.32, 0.245])
    bx = fig.add_axes([0.637, 0.536, 0.30, 0.245])
    methods = [
        ("Fixed two frames", "fixed2"),
        ("Score ranking", "score"),
        ("Raw joint model", "raw"),
        ("Count objective", "count"),
        ("Frozen net model", "net"),
    ]
    for a in [ax, bx]:
        a.set_ylim(4.6, -0.6)
        a.set_axisbelow(True)
        a.grid(axis="x", color=LINE)
    ax.set_xlim(0, 140)
    ax.set_xticks(range(0, 141, 35))
    ax.set_yticks(range(5), [x for x, _ in methods])
    ax.set_xlabel("Automatic links", labelpad=6)
    bx.set_yticks([])
    bx.set_xlim(0, 0.25)
    bx.set_xticks([0, 0.05, 0.1, 0.15, 0.2, 0.25])
    bx.xaxis.set_major_formatter(PercentFormatter(1, 0))
    bx.axvline(0.1, ls="--", lw=1.7, c=INK)
    bx.text(0.1, -0.88, "10% target", ha="center", fontsize=9)
    bx.set_xlabel("Observed strict failure rate", labelpad=6)
    for i, (_, m) in enumerate(methods):
        r = s.loc[m]
        col = RUST if r.strict > 0.1 else TEAL
        ax.barh(i, r.auto, color=BLUE if m != "net" else INK, height=0.52)
        ax.text(r.auto + 2, i, str(r.auto), va="center", weight="bold")
        bx.plot([0, r.strict], [i, i], c=col, lw=2)
        bx.scatter([r.strict], [i], color=col, s=57, zorder=4)
        bx.text(
            0.264, i, f"{r.strict:.1%}", va="center", color=col, weight="bold"
        )
    title(0.045, 0.395, "B    Frozen model by video")
    title(0.537, 0.395, "C    First choice with direct support")
    fig.text(0.045, 0.349, "Video", color=GRAY)
    for x, lab in [(0.205, "Automatic"), (0.305, "Unresolved"), (0.402, "Strict rate")]:
        fig.text(x, 0.349, lab, ha="right", color=GRAY)
    for i, r in enumerate(v.query("method=='net'").sort_values("seq").itertuples()):
        y = 0.302 - i * 0.044
        fig.text(0.045, y, str(int(r.seq[3:10])))
        for x, val in [
            (0.205, str(r.auto)),
            (0.305, str(r.unknown)),
            (0.402, f"{r.strict:.1%}" if r.auto else "—"),
        ]:
            fig.text(
                x,
                y,
                val,
                ha="right",
                color=(RUST if x == 0.402 and r.strict > 0.1 else INK),
            )
    for y in [0.335, 0.106]:
        fig.add_artist(Line2D([0.045, 0.402], [y, y], lw=1, color=LINE))
    fig.text(
        0.045, 0.069, "—   No automatic links, rate undefined.", color=GRAY, fontsize=9
    )
    for i, (name, key) in enumerate(
        [("Eligible review pool", "pool"), ("Randomized subset", "trial")]
    ):
        r = q.loc[key]
        y = 0.332 - i * 0.13
        fig.text(0.537, y, f"{name}   /   {r.events} breaks", color=GRAY)
        fig.text(
            0.537, y - 0.055, f"{r.score}   →   {r.joint}", weight="bold", fontsize=15
        )
        fig.text(
            0.91,
            y - 0.055,
            f"Net gain   {r.joint-r.score:d}",
            weight="bold",
            color=TEAL if r.joint > r.score else GRAY,
            ha="right",
        )
    fig.text(
        0.537,
        0.069,
        "Score → competition ranking. Counts use references only.",
        color=GRAY,
        fontsize=9,
    )
    fig.savefig(out, dpi=175)
    plt.close(fig)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    draw(parser.parse_args().out)
