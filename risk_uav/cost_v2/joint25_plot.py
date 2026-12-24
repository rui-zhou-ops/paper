"""Recreate the joint risk sensitivity figure from public summaries."""

import argparse
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from capacity import read
from joint25_audit import DEST


def normalize_svg(path):
    # Keep the generated vector source identical across LF and CRLF platforms.
    lines = path.read_bytes().splitlines()
    path.write_bytes(b"\n".join(line.rstrip() for line in lines) + b"\n")


def plot(data, out):
    out.mkdir(parents=True, exist_ok=False)
    matplotlib.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "text.color": "#193247",
            "axes.spines.right": False,
            "axes.spines.top": False,
            "axes.spines.left": False,
            "axes.edgecolor": "#a5b3c0",
            "xtick.color": "#324e63",
            "ytick.color": "#324e63",
            "svg.hashsalt": "joint25",
            "svg.fonttype": "none",
        }
    )
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.25))
    fig.subplots_adjust(left=0.065, right=0.97, bottom=0.23, top=0.69, wspace=0.19)
    fig.text(
        0.04,
        0.91,
        "How many link scores would have to improve?",
        fontsize=19,
        weight="bold",
    )
    fig.text(
        0.04,
        0.845,
        "Minimum edits on frozen graphs, with a 10% prediction budget per video and a 10% strict batch limit.",
        fontsize=11,
    )
    colors = ["#226a88", "#59a597", "#db9333", "#984952"]
    for ax, node, top in zip(axes, [24, 25], [130, 215]):
        rows = [r for r in data if int(r["node"]) == node]
        ax.set_title(f"Node {node}", loc="left", weight="bold", pad=12)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=7)
        ax.grid(axis="y", color="#e1e7eb")
        ax.set_ylim(0, top)
        ax.set_yticks(range(0, top + 1, 30 if node == 24 else 50))
        ax.set_ylabel("Minimum edited links", color="#324e63", labelpad=8)
        for i, (color, k) in enumerate(zip(colors, [0, 1, 5, 10])):
            ys = [int(r[f"d{k}"]) for r in rows]
            bars = ax.bar(
                [a + 0.208 * (i - 1.5) for a in range(3)],
                ys,
                0.194,
                color=color,
                label=f"{k}%",
            )
            ax.bar_label(bars, padding=3, fontsize=9, weight="bold")
        ax.set_xticks([0, 1, 2], [r["volume"] + " links" for r in rows])
        ax.set_xlim(-0.5, 2.5)
    fig.text(0.04, 0.095, "Residual loss floor per edited link", weight="bold")
    axes[0].legend(
        loc="center left",
        bbox_to_anchor=(0.336, 0.102),
        bbox_transform=fig.transFigure,
        ncol=4,
        frameon=False,
        handlelength=1.4,
        columnspacing=1.65,
    )
    fig.text(
        0.04,
        0.038,
        "Retrospective sensitivity analysis using historical reference labels. The counts are theoretical requirements, not measured gains.",
        fontsize=9,
        color="#435d71",
    )
    fig.savefig(out / "minimum.png", dpi=180)
    fig.savefig(out / "minimum.svg", metadata={"Date": None})
    normalize_svg(out / "minimum.svg")
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    plot(read(DEST / "sensitivity/summary.csv"), p.parse_args().out)
