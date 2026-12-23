"""Render node 22 summaries from public aggregate tables only."""

from pathlib import Path
from argparse import ArgumentParser
import csv
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).parent / "results/proximal"


def read(name):
    with (ROOT / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def draw(out):
    if out.exists():
        raise FileExistsError(out)
    ink, teal, amber, gray, faint = (
        "#142F44",
        "#00776B",
        "#BB591D",
        "#496579",
        "#DBE3E8",
    )
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": ink,
            "axes.labelcolor": ink,
            "font.size": 10,
            "xtick.color": gray,
            "ytick.color": ink,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
        }
    )
    fig = plt.figure(figsize=(14, 7.6), facecolor="white")
    fig.text(
        0.054,
        0.92,
        "Candidate ranking, automatic links and human review",
        fontsize=20,
        weight="bold",
    )
    fig.text(
        0.055,
        0.87,
        "NODE 22     /     A and B use three held-out videos.    C uses a separate matched pilot on earlier footage.",
        color=gray,
        fontsize=11,
    )
    a = fig.add_axes([0.144, 0.515, 0.313, 0.24])
    b = fig.add_axes([0.574, 0.46, 0.363, 0.30])
    c = fig.add_axes([0.144, 0.14, 0.628, 0.135])
    for x, y, s in [
        (0.055, 0.794, "A    First choices with direct support"),
        (0.525, 0.794, "B    Automatic decisions across 376 events"),
        (0.055, 0.329, "C    Active time per three-candidate group"),
    ]:
        fig.text(x, y, s, fontsize=13, weight="bold")
    rank = {
        r["model"]: int(r["direct"])
        for r in read("diagnosis/matched_rank")
        if r["seq"] == "total" and r["layer"] == "all"
    }
    order = ["eligible_score", "static", "local", "points", "joint"]
    for j, m in enumerate(order):
        a.barh(j, 116, color="#F0F4F6", height=0.64)
        a.barh(j, rank[m], color=teal if j == 4 else gray, height=0.64)
        a.text(
            rank[m] - 2,
            j,
            str(rank[m]),
            va="center",
            ha="right",
            weight="bold",
            color="white",
        )
    a.set_yticks(
        range(5),
        [
            "Original score",
            "Static model",
            "+ Endpoints",
            "+ Optical flow",
            "+ Competition",
        ],
    )
    a.invert_yaxis()
    a.set_xticks([0, 30, 60, 90, 116])
    a.set_xlim(0, 116)
    a.set_xlabel("Events with a supported first choice, out of 116")
    a.tick_params(axis="both", length=0)
    results = {
        r["method"]: r
        for r in read("analysis/decisions")
        if r["seq"] == "total" and r["node"] == "22"
    }
    results.update(
        {
            r["method"]: r
            for r in read("legacy/automatic")
            if r["method"] == "fixed_volume"
        }
    )
    b.axhspan(0, 0.10, xmin=0, xmax=25 / 55, color="#DEF3EE")
    b.axhline(0.1, color=teal, lw=1, ls="--")
    b.axvline(325, color=gray, lw=1, ls=":")
    for m, label, dx, dy, color, mark in [
        ("fixed2", "Fixed two frames", 9, 5, gray, "o"),
        ("score", "Simple score", 0, 10, gray, "o"),
        ("fixed_volume", "Fixed quota", -71, -16, teal, "o"),
        ("joint_volume", "Equal volume", 11, -5, teal, "D"),
        ("joint", "Joint model", -48, 9, amber, "o"),
    ]:
        q = results[m]
        pos = (int(q["manual"]), float(q["strict"]))
        b.scatter(*pos, s=67, color=color, marker=mark, zorder=4)
        b.annotate(
            label,
            pos,
            xytext=(dx, dy),
            textcoords="offset points",
            color=color,
            weight="bold",
            fontsize=9,
        )
    b.text(301, 0.015, "Risk and task targets", color=teal, fontsize=9)
    b.text(354, 0.104, "10%", ha="right", color=teal)
    b.set(
        xlim=(300, 355),
        ylim=(0, 0.202),
        xticks=[300, 310, 320, 325, 335, 345, 355],
        yticks=[0, 0.05, 0.10, 0.15, 0.20],
    )
    b.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    b.set_ylabel("Strict failure rate")
    b.set_xlabel("Events requiring human review")
    trial = {r["arm"]: r for r in read("observed/timing")}
    for j, k in enumerate(["ordinary", "adaptive"]):
        total = float(trial[k]["active_s"]) / 8
        first = float(trial[k]["first_s"]) / 8
        c.barh(j, first, color=ink, height=0.6)
        c.barh(j, total - first, left=first, color=teal, height=0.6)
        for pos, val in [(first / 2, first), ((first + total) / 2, total - first)]:
            c.text(
                pos,
                j,
                f"{val:.2f}",
                va="center",
                ha="center",
                color="white",
                weight="bold",
            )
        c.text(total + 0.25, j, f"{total:.2f} s", va="center", weight="bold")
    c.set_yticks([0, 1], ["Ordinary", "Adaptive"])
    c.invert_yaxis()
    c.set_xlim(0, 24)
    c.set_xticks([])
    c.tick_params(length=0)
    fig.text(0.522, 0.33, "First submission", color=ink, weight="bold")
    fig.text(0.644, 0.33, "Later work and revisits", color=teal, weight="bold")
    fig.text(
        0.785, 0.224, "+10.27 s per group", weight="bold", color=amber, fontsize=13
    )
    fig.text(0.785, 0.176, "8 pairs, exact p = 0.029", color=gray, fontsize=10)
    fig.text(
        0.055,
        0.060,
        "Direct support excludes detected skips. Strict failures include unresolved links. Equal volume is diagnostic. Pilot times exclude independent acceptance checks.",
        fontsize=9,
        color=gray,
    )
    fig.savefig(out, dpi=155, metadata={"Software": "Matplotlib"})
    plt.close(fig)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    draw(p.parse_args().out)
