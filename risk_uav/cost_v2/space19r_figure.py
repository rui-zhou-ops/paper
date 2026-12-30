"""Two-panel quantitative comparison at 16.4 cm, using only aggregate CSV rows.

Left: the two sharp loss orders on separate constructed sequences. Right:
misses of the optimized score persist under relaxation. No sampling error bars.
"""

from pathlib import Path
import csv
import sys
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullLocator

ink = "#193141"
blue = "#17587b"
orange = "#b9511c"
mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "pdf.fonttype": 42,
        "svg.fonttype": "none",
        "text.color": ink,
        "axes.labelcolor": ink,
        "xtick.color": ink,
        "ytick.color": ink,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#95acba",
        "axes.linewidth": 0.65,
        "xtick.major.size": 3,
        "ytick.major.size": 3,
        "axes.axisbelow": True,
        "legend.frameon": False,
    }
)


def figure(src, out):
    def data(name):
        with (src / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    fig, (a, b) = plt.subplots(1, 2, figsize=(6.46, 2.63))
    fig.subplots_adjust(left=0.107, right=0.983, wspace=0.35, bottom=0.2, top=0.87)
    for ax, title in zip(
        (a, b), ("(a)  Constructed trajectories", "(b)  568 development segments")
    ):
        ax.set_title(title, loc="left", fontsize=9, fontweight="bold", pad=9, color=ink)
        ax.grid(axis="y", color="#d6e2e9", lw=0.55)
    for kind, label, col, sym in [
        ("peaks", "Alternating peaks", blue, "o-"),
        ("spin", "Planar turns", orange, "s--"),
    ]:
        z = [d for d in data("series") if d["case"] == kind]
        x = [int(d["r"]) for d in z]
        y = [(float(d["loss_D_low"]) + float(d["loss_D_high"])) / 2 for d in z]
        a.loglog(x, y, sym, label=label, c=col, ms=3.5, lw=1.4)
    a.set_xticks(x, [str(v) for v in x])
    a.set_ylim(3e-5, 1.0)
    a.set_yticks([1, 0.1, 0.01, 0.001, 0.0001])
    a.set_xlabel(r"Window length $r$ (grid positions)")
    a.set_ylabel(r"Relative loss $(E-Q_r)/D$")
    a.legend(loc="lower left", fontsize=7.4, handlelength=1.5)
    z = [d for d in data("rates") if d["group"] == "all"]
    x = [int(d["um"]) / 1000 for d in z]
    b.set_xscale("log")
    b.set_xticks(
        [0.1, 0.5, 1, 2, 5, 10, 20, 50, 100],
        ["0.1", "0.5", "1", "2", "5", "10", "20", "50", "100"],
    )
    b.tick_params(axis="x", labelsize=7)
    b.set_xlim(0.078, 164)
    b.set_ylim(-18, 589)
    b.set_yticks(range(0, 501, 100))
    b.set_xlabel(r"Strict tolerance $\eta$ (mm)")
    b.set_ylabel("Segments")
    for key, label, col, sym in [
        ("shorter", "Shorter window", blue, "o-"),
        ("accept", "Summed score passes", orange, "s--"),
    ]:
        v = [int(d[key]) for d in z]
        b.plot(x, v, sym, label=label, c=col, ms=3.6, lw=1.4)
        for i in (2, 8):
            b.annotate(
                str(v[i]),
                (x[i], v[i]),
                xytext=(0, 6),
                textcoords="offset points",
                ha="center",
                color=col,
                fontsize=7.4,
                fontweight="bold",
            )
    b.legend(loc="upper left", fontsize=7.4, handlelength=1.5)
    for ax in [a, b]:
        ax.xaxis.set_minor_locator(NullLocator())
        ax.yaxis.set_minor_locator(NullLocator())
    for ext in ("pdf", "png", "svg"):
        fig.savefig(out / ("scales." + ext), dpi=600, facecolor="white")
    fig.savefig(out / "preview.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    figure(*map(Path, sys.argv[1:]))
