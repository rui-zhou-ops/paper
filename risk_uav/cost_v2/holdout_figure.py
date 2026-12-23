"""Node 24 review figure. Reads only the public four-arm aggregates."""

from argparse import ArgumentParser
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

PUBLIC = Path(__file__).parent / "results/holdout/observed"
INK, MUTED, GRID = "#16344b", "#496276", "#D8E4E9"
BLUE, TEAL, GOLD = "#325F91", "#007267", "#EDB255"


def read(key):
    return pd.read_csv(PUBLIC / (key + ".csv"))


def draw(out):
    if out.exists():
        raise FileExistsError(out)
    arms = ["score_full", "joint_full", "score_stop", "joint_stop"]
    labels = [
        "A    Score  /  Full",
        "B    Competition  /  Full",
        "C    Score  /  Stop allowed",
        "D    Competition  /  Stop allowed",
    ]
    costs = (
        read("timing").pivot(index="arm", columns="stage", values="active_s").loc[arms]
    )
    totals = read("totals").set_index("arm").loc[arms]
    costs = costs.div(totals.events, axis=0)
    factors = read("contrasts").set_index("factor")
    p = read("effects").set_index("factor").holm
    q = read("quality").query("stage=='final'").sum(numeric_only=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10.5,
            "text.color": INK,
            "xtick.color": MUTED,
            "ytick.color": INK,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            **{"axes.spines." + k: False for k in ["left", "right", "top", "bottom"]},
        }
    )
    fig = plt.figure(figsize=(12, 8), facecolor="white")

    def text(x, y, s, size=10.5, color=INK, weight="normal", **kw):
        fig.text(x, y, s, fontsize=size, color=color, weight=weight, **kw)

    text(0.045, 0.935, "Review time after quality checks and rework", 19, weight="bold")
    text(
        0.045,
        0.89,
        "Five videos   /   Eight randomized blocks   /   32 distinct trajectory breaks   /   One reviewer",
        11,
        MUTED,
    )
    text(0.045, 0.817, "A    Mean active seconds per break", 13, weight="bold")
    ax = fig.add_axes([0.28, 0.50, 0.65, 0.274])
    ax.set_xlim(0, 23)
    ax.set_ylim(3.55, -0.55)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=GRID)
    ax.set_xticks([0, 5, 10, 15, 20])
    y = np.arange(4)
    ax.set_yticks(y, labels, ha="right")
    ax.tick_params(axis="y", pad=12)
    start = np.zeros(4)
    legend = []
    for key, name, color in [
        ("initial", "Initial review", BLUE),
        ("qa", "Quality check", TEAL),
        ("redo", "Rework", GOLD),
    ]:
        times = costs[key].to_numpy()
        ax.barh(y, times, left=start, height=0.6, color=color)
        legend.append(Patch(color=color, label=name))
        for j, t in enumerate(times):
            if t >= 1.5:
                ax.text(
                    start[j] + t / 2,
                    j,
                    f"{t:.2f}",
                    ha="center",
                    va="center",
                    color=INK if color == GOLD else "white",
                    fontsize=9,
                )
        start += times
    if costs.pending.sum() != 0 or not np.allclose(start, totals.per_event_s):
        raise ValueError("Revisit accounting or update the plot for additional rounds")
    for j, t in enumerate(start):
        ax.text(t + 0.3, j, f"{t:.2f}", va="center", weight="bold")
    fig.legend(
        handles=legend,
        bbox_to_anchor=(0.95, 0.844),
        loc="upper right",
        ncol=3,
        frameon=False,
        handlelength=1,
    )
    text(0.045, 0.414, "B    Mean difference in seconds per break", 13, weight="bold")
    text(0.90, 0.412, "Holm-adjusted p", 10, MUTED, ha="center")
    lo = fig.add_axes([0.28, 0.247, 0.524, 0.13])
    lo.set_xlim(-10, 5)
    lo.set_xticks([-10, -8, -6, -4, -2, 0, 2, 4])
    lo.set_ylim(1.53, -0.53)
    lo.set_yticks([0, 1], ["Competition vs score", "Stop allowed vs full"])
    lo.tick_params(axis="y", pad=12)
    lo.grid(axis="x", color=GRID)
    lo.axvline(0, color=INK, ls="--", lw=1.2)
    for i, key in enumerate(("ranking", "stopping")):
        r = factors.loc[key]
        lo.plot([r.lower95_s, r.upper95_s], [i, i], color=BLUE, lw=2, marker="|", ms=10)
        lo.scatter([r.delta_s], [i], s=68, c=INK, zorder=4)
        lo.text(r.delta_s + 0.2, i - 0.14, f"{r.delta_s:+.2f}", weight="bold")
        text(
            0.90,
            0.377 - (i + 0.53) * 0.13 / 2.06,
            f"{p[key]:.3f}",
            12,
            ha="center",
            va="center",
            weight="bold",
        )
    text(
        0.045,
        0.17,
        "Negative differences indicate less time. Lines show exploratory 95% intervals assuming a constant additive effect.",
        10,
        MUTED,
    )
    text(
        0.045,
        0.112,
        f"Final links    {int(q.direct)} directly supported   /   {int(q.unknown)} unresolved by reference   /   {int(q.wrong)} known wrong links",
        11,
        weight="bold",
    )
    text(
        0.045,
        0.062,
        "All 32 breaks were checked. Three needed rework. No additional adjudication round was triggered.",
        10,
        MUTED,
    )
    fig.savefig(out, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    draw(parser.parse_args().out)
