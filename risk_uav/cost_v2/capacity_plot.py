"""Plot the deterministic minimum worst-video predicted loss, from released profiles."""

from argparse import ArgumentParser
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from capacity import PUBLIC, UNIT, frontier, read, check


def plot(out):
    curves = read(PUBLIC / "profiles/curves.csv")
    data = [r for r in read(PUBLIC / "analysis/summary.csv") if r["stage"] == "frozen"]
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 7.5,
            "svg.fonttype": "none",
            "svg.hashsalt": "capacity25A",
            "pdf.fonttype": 42,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.linewidth": 0.65,
            "axes.edgecolor": "#697480",
            "xtick.color": "#394858",
            "ytick.color": "#394858",
            "xtick.major.size": 2.5,
            "ytick.major.size": 2.5,
        }
    )
    main, other, accent, ink = "#224e78", "#008577", "#ac4c16", "#283946"
    fig, axes = plt.subplots(1, 2, figsize=(178 / 25.4, 75 / 25.4), sharey=True)
    fig.subplots_adjust(left=0.091, right=0.971, top=0.765, bottom=0.18, wspace=0.155)
    for ax, row, tag, videos in zip(axes, data, "ab", (5, 8), strict=True):
        node = row["node"]
        target = int(row["target"])
        group = [r for r in curves if r["node"] == node and r["stage"] == "frozen"]
        names = sorted({r["seq"] for r in group})
        check(len(names) == videos, "Roster")
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 22)
        ax.set_xticks(range(0, 101, 20))
        ax.set_yticks(range(0, 21, 5))
        ax.grid(axis="y", color="#dfe4e7", linewidth=0.45)
        ax.set_axisbelow(True)
        ax.set_title(
            f"Node {node}   ·   {videos} videos",
            loc="left",
            fontsize=8.5,
            color=ink,
            pad=7,
        )
        ax.text(
            -0.125,
            1.05,
            tag,
            transform=ax.transAxes,
            weight="bold",
            fontsize=10,
            color=ink,
        )
        ax.axhline(10, color=accent, lw=0.95, ls=(0, (4, 2)))
        ax.axvline(target, color="#707b86", lw=0.85, ls=(0, (1.5, 2)))
        ax.text(
            target - 1.5, 1.1, f"Target {target}", ha="right", color=ink, fontsize=7
        )
        for field, cap, color, style, key in [
            ("pred_ticks", "pred_k", main, "-", "min_worst"),
            (
                "identity_ticks",
                "identity_only_k",
                other,
                (0, (3, 1.4)),
                "identity_only_min_worst",
            ),
        ]:
            values, _ = frontier(
                [[int(r[field]) for r in group if r["seq"] == s] for s in names]
            )
            y = [float(v / UNIT) * 100 for v in values[:100]]
            k = int(row[cap])
            check(
                sum(v * 10 <= UNIT for v in values) == k
                and abs(y[target - 1] / 100 - float(row[key])) < 1e-9,
                "Plot disagrees with summary",
            )
            ax.step(range(1, 101), y, where="post", lw=1.25, ls=style, color=color)
            ax.plot(
                k,
                y[k - 1],
                marker="o" if color == main else "s",
                color=color,
                ms=3.4,
                zorder=5,
            )
            ax.annotate(
                str(k),
                (k, y[k - 1]),
                xytext=((-5, 6) if color == main else (3, -11)),
                textcoords="offset points",
                color=color,
                weight="bold",
                ha="center",
            )
            if color == main:
                ax.plot(target, y[target - 1], "o", color=color, ms=3.4)
                ax.annotate(
                    f"{y[target-1]:.2f}%",
                    (target, y[target - 1]),
                    xytext=(-3, 6),
                    textcoords="offset points",
                    color=color,
                    ha="right",
                    weight="bold",
                )
    axes[0].set_ylabel("Minimum worst-video\npredicted loss (%)", color=ink)
    fig.supxlabel(
        "Number of automatic links requested across the batch",
        y=0.023,
        fontsize=8,
        color=ink,
    )
    fig.legend(
        handles=[
            Line2D(
                [], [], color=main, marker="o", ms=3.2, lw=1.25, label="Frozen score"
            ),
            Line2D(
                [],
                [],
                color=other,
                marker="s",
                ms=3.2,
                lw=1.25,
                ls="--",
                label="Identity-only relaxation",
            ),
            Line2D([], [], color=accent, lw=1, ls="--", label="10% prediction budget"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.997),
        ncol=3,
        frameon=False,
    )
    out.mkdir(parents=True, exist_ok=False)
    fig.savefig(out / "bounds.png", dpi=300)
    svg = out / "bounds.svg"
    fig.savefig(svg, metadata={"Date": None})
    # Stable text across platforms, including multiline SVG path coordinates.
    lines = svg.read_text(encoding="utf-8").splitlines()
    svg.write_text(
        "".join(line.rstrip() + "\n" for line in lines), encoding="utf-8", newline="\n"
    )
    plt.close(fig)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    plot(parser.parse_args().out)
