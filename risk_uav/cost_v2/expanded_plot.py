"""Node 25 active review times, from public aggregate files only."""

from argparse import ArgumentParser
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent / "results/expanded/observed"
INK, MUTED, GRID = "#143046", "#456077", "#D9E4E9"
COLORS = ["#295689", "#168179", "#E3AE44", "#BD5733"]
STAGES = ["initial", "qa", "redo", "pending"]


def draw(out):
    if out.exists():
        raise FileExistsError(out)
    keys = ["rank", "ending", "check"]
    t = pd.read_csv(ROOT / "timing.csv").pivot(
        index=keys, columns="stage", values="active_s"
    )[STAGES]
    n = pd.read_csv(ROOT / "totals.csv").set_index(keys).events
    e = pd.read_csv(ROOT / "effects.csv").query("stage=='total'").set_index("factor")
    use = pd.read_csv(ROOT / "flow.csv").set_index("subset").loc["batch"]
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": INK,
            "xtick.color": MUTED,
            "ytick.color": INK,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            **{"axes.spines." + x: False for x in ("left", "right", "bottom", "top")},
        }
    )
    fig = plt.figure(figsize=(12, 9.5))

    def note(x, y, line, sz=11, bold=False, **kw):
        fig.text(
            x,
            y,
            line,
            fontsize=sz,
            weight="bold" if bold else "normal",
            color=INK if bold else MUTED,
            **kw,
        )

    note(
        0.045, 0.946, "Time per trajectory break, including follow-up review", 20, True
    )
    note(
        0.045,
        0.902,
        f"{n.sum()} cases   /   12 randomized blocks   /   1 reviewer   /   active seconds per assigned case",
    )
    fig.legend(
        handles=[
            Patch(facecolor=c, label=l)
            for c, l in zip(
                COLORS,
                ["Initial review", "Quality check", "Rework", "Unresolved-case review"],
                strict=True,
            )
        ],
        bbox_to_anchor=(0.036, 0.88),
        loc="upper left",
        ncol=4,
        frameon=False,
        fontsize=11,
        columnspacing=2.0,
        handlelength=1.4,
    )
    note(0.045, 0.798, "A    Randomized comparisons", 13, True)
    note(0.955, 0.798, "48 cases per level", 10, ha="right")

    def panel(bottom, height, positions, table, labels, limit):
        ax = fig.add_axes([0.325, bottom, 0.618, height])
        ax.set_ylim(limit, -0.6)
        ax.set_xlim(0, 25)
        ax.set_xticks(range(0, 26, 5))
        ax.set_yticks(positions, labels, fontsize=10.5)
        ax.tick_params(axis="y", pad=12)
        ax.set_axisbelow(True)
        ax.grid(axis="x", color=GRID)
        start = np.zeros(len(positions))
        for c, vals in zip(COLORS, table.T, strict=True):
            ax.barh(positions, vals, left=start, height=0.69, color=c)
            start += vals
        for y, val in zip(positions, start, strict=True):
            ax.text(
                val + 0.28, y, f"{val:.2f}", va="center", fontsize=10.5, weight="bold"
            )
        return ax

    groups = [("ending", "full", "stop"), ("check", "single", "batch")]
    marginal = np.array(
        [
            t.xs(level, level=key).sum().to_numpy() / n.xs(level, level=key).sum()
            for key, *levels in groups
            for level in levels
        ]
    )
    ax = panel(
        0.568,
        0.206,
        [0, 1, 2.65, 3.65],
        marginal,
        [
            "Full initial review",
            "Early stopping allowed",
            "Individual check",
            "Batch option offered",
        ],
        4.25,
    )
    for y, f in [(0.5, "stopping"), (3.15, "acceptance")]:
        ax.text(
            24.9,
            y,
            f"{e.at[f,'delta_s']:+.2f} s\nHolm p = {e.at[f,'holm']:.2f}",
            ha="right",
            va="center",
            fontsize=10,
            color=MUTED,
        )
    note(0.045, 0.493, "B    All eight assignments", 13, True)
    note(0.955, 0.493, "12 cases per combination", 10, ha="right")
    cells = [
        (r, s, q)
        for r in ["score", "joint"]
        for s in ["full", "stop"]
        for q in ["single", "batch"]
    ]
    rows = t.div(n, axis=0).loc[cells]
    labels = [
        f"{'Score' if r=='score' else 'Competition'}   /   {'Full' if s=='full' else 'Early'}   /   {'Individual' if q=='single' else 'Batch'}"
        for r, s, q in cells
    ]
    panel(0.138, 0.328, [0, 1, 2, 3, 4.7, 5.7, 6.7, 7.7], rows.to_numpy(), labels, 8.3)
    note(
        0.045,
        0.065,
        f"Batch confirmation was recorded in {use.used} of {use.events} assigned cases. Both adjusted p-values refer to total time.",
        10.5,
    )
    note(
        0.045,
        0.034,
        "Viewing details is included. Pauses, later box correction and independent adjudication are excluded.",
        10.5,
    )
    fig.savefig(out, dpi=155, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    draw(parser.parse_args().out)
