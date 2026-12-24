"""Recreate the two-panel development figure from published counts alone."""

from argparse import ArgumentParser
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from capacity import read
from motion25_audit import OLD
from motion25_joint import DEST

INK = "#17344c"
GREY = "#607583"
TEAL = "#00776d"
RUST = "#bf5028"
GRID = "#dce5ea"


def draw(out):
    out.mkdir(parents=True, exist_ok=False)
    x = {(r["node"], r["method"]): r for r in read(DEST / "summary.csv")}
    old = {(r["node"], r["method"]): r for r in read(OLD / "summary.csv")}
    plt.rcParams.update(
        {
            "font.size": 10.5,
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": GREY,
            "ytick.color": GREY,
            "axes.edgecolor": GRID,
            "svg.hashsalt": "motion25",
            "font.family": "DejaVu Sans",
        }
    )
    fig = plt.figure(figsize=(12.8, 5.75))
    a, b = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1.4, 1]})
    fig.subplots_adjust(top=0.805, bottom=0.23, left=0.073, right=0.96, wspace=0.29)
    fig.text(0.04, 0.925, "Strict risk and automated coverage", weight="bold", size=18)
    fig.text(
        0.04,
        0.872,
        "Four held-out development batches   /   24 camera IDs   /   2,181 breakpoints",
        color=GREY,
        size=11,
    )
    for ax in (a, b):
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(length=0, pad=6)
        ax.set_axisbelow(True)
    a.set_title("A   Pooled decisions", loc="left", pad=8, weight="bold", fontsize=12)
    a.set(
        xlim=(0, 415),
        ylim=(0, 36),
        xticks=[0, 100, 200, 265, 350, 400],
        yticks=[0, 10, 20, 30],
        xlabel="Automatic links",
        ylabel="Strict failure rate (%)",
    )
    a.grid(axis="y", color=GRID, lw=0.7)
    a.add_patch(Rectangle((265, 0), 150, 10, color="#daf1e7", zorder=0))
    a.axvline(265, ls="--", c=TEAL, lw=1)
    a.axhline(10, ls="--", c=TEAL, lw=1)
    a.text(339, 5.3, "Joint target", color=TEAL, ha="center", weight="bold")
    a.text(339, 2.7, "≥ 265 and ≤ 10%", color=TEAL, ha="center")
    for (node, m), r in x.items():
        if node == "all":
            a.scatter(
                int(r["auto"]),
                100 * float(r["risk"]),
                color="#9badbb",
                s=35,
                edgecolor="white",
                lw=0.5,
            )
    for source, key, lab, tx, ty, c in [
        (old, "fixed2", "Fixed two frames", 152, 33, INK),
        (old, "score", "Simple score", 317, 25, INK),
        (old, "count", "Prior count", 6, 1.1, INK),
        (x, "stack_CRT", "Primary CRT", 142, 11.95, RUST),
        (x, "scene_RT", "Scene RT", 143, 6, TEAL),
    ]:
        r = source["all", key]
        xp = int(r["auto"])
        yp = 100 * (xp - int(r["correct"])) / xp
        a.scatter(
            xp,
            yp,
            c=c,
            s=66,
            marker="D" if source is old else "o",
            zorder=4,
            ec="white",
        )
        a.annotate(
            lab,
            (xp, yp),
            xytext=(tx, ty),
            color=c,
            fontsize=10,
            va="center",
            weight="bold",
            arrowprops={"arrowstyle": "-", "lw": 0.85, "color": c},
        )
    b.set_title(
        "B   Scene RT by held-out batch", loc="left", pad=8, weight="bold", fontsize=12
    )
    b.set(
        xlim=(-1, 27),
        ylim=(-0.65, 4.7),
        xticks=[0, 5, 10, 15, 20, 25],
        xlabel="Strict failure rate (%)",
    )
    b.set_yticks([4, 3, 2, 1, 0], ["19", "20", "21", "22", "Pooled"])
    b.grid(axis="x", color=GRID, lw=0.7)
    b.axvline(10, ls="--", c=TEAL, lw=1)
    b.axhspan(-0.55, 0.55, color="#edf3f6", zorder=0)
    for i, node in enumerate(["19", "20", "21", "22", "all"]):
        r = x[node, "scene_RT"]
        t = 100 * float(r["risk"])
        c = TEAL if t <= 10 else RUST
        b.plot([0, t], [4 - i] * 2, c=c, lw=3, solid_capstyle="round")
        b.scatter(t, 4 - i, color=c, s=65, zorder=3)
        b.text(
            11 if node == "all" else t + 1,
            4 - i,
            r["failed"] + " / " + r["auto"],
            va="center",
            weight="bold",
            color=c,
        )
    fig.text(
        0.04,
        0.066,
        "Diamonds mark archived controls. Circles show new configurations. Fractions give strict failures / automatic links.",
        color=GREY,
        size=10,
    )
    fig.text(
        0.04,
        0.025,
        "Scene RT is an exploratory comparison. No independent videos or human time measurements were added.",
        color=GREY,
        size=10,
    )
    fig.savefig(out / "coverage.png", dpi=155)
    svg = out / "coverage.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(
        "".join(
            line.rstrip() + "\n" for line in svg.read_text(encoding="utf8").splitlines()
        ),
        encoding="utf8",
        newline="\n",
    )
    plt.close(fig)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    draw(p.parse_args().out)
