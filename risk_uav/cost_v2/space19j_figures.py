"""Draw original paper figures from public summaries only. No solver, inputs or network."""

from pathlib import Path
import csv, sys
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

blue = "#17587b"
gold = "#b9511c"
ink = "#193141"
teal = "#137465"
mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "text.color": ink,
        "axes.labelcolor": ink,
        "xtick.color": ink,
        "ytick.color": ink,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#9db3be",
        "axes.linewidth": 0.65,
        "xtick.major.size": 3,
        "ytick.major.size": 3,
        "axes.axisbelow": True,
        "pdf.fonttype": 42,
    }
)


def table(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def save(fig, dest, name):
    fig.savefig(dest / (name + ".png"), dpi=600, facecolor="white")
    fig.savefig(
        dest / (name + ".pdf"),
        facecolor="white",
        metadata={"CreationDate": None, "ModDate": None},
    )
    plt.close(fig)


def render(folder, dest):
    dest.mkdir(parents=True, exist_ok=True)
    t = table(folder, "synthetic")
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.52, 2.85))
    fig.subplots_adjust(left=0.088, right=0.98, bottom=0.195, top=0.74, wspace=0.24)
    for ax, family, title in [
        (a, "scalar", "(a)  Alternating peaks"),
        (b, "rotation", "(b)  Planar turns"),
    ]:
        q = [
            v for v in t if v["n"] == "9" and v["family"] == family and int(v["r"]) >= 2
        ]
        ax.set_title(
            title, loc="left", fontsize=10, pad=8, color=ink, fontweight="bold"
        )
        ax.set(
            xlim=(1.7, 9.3),
            ylim=(-0.4, 10.6),
            xticks=range(2, 10),
            yticks=range(0, 11, 2),
            xlabel="Position budget, $r$",
        )
        ax.grid(axis="y", lw=0.55, color="#d9e2e4")
        for key, label, color, style, marker in [
            ("P", "Arbitrary subset  $P_r$", blue, "-", "o"),
            ("Q", "Contiguous window  $Q_r$", gold, "--", "s"),
        ]:
            rad = [(int(x[key + "_lo_nm"]) + int(x[key + "_hi_nm"])) / 2e6 for x in q]
            ax.plot(
                range(2, 10),
                rad,
                style,
                linewidth=1.6,
                color=color,
                marker=marker,
                markersize=4.6 if key == "P" else 3.2,
                markeredgewidth=1,
                markerfacecolor=color if key == "P" else "white",
                label=label,
            )
    a.set_ylabel("Fitted radius (mm)")
    fig.legend(
        *a.get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.52, 1.02),
        ncol=2,
        frameon=False,
    )
    save(fig, dest, "profiles")
    counts = table(folder, "transition")
    groups = [0, 2, 3, 4, 5, 6, 7]
    C = np.zeros((7, 6), int)
    for row in counts:
        if row["group"] == "all":
            C[groups.index(int(row["exact"])), groups.index(int(row["approx"]))] = int(
                row["count"]
            )
    assert C.sum() == 1141 and C.trace() == 1054
    fig, (a, b) = plt.subplots(
        1, 2, figsize=(6.52, 3.17), gridspec_kw={"width_ratios": [1.08, 1]}
    )
    fig.subplots_adjust(left=0.093, right=0.960, bottom=0.20, top=0.83, wspace=0.32)
    for ax, title in [(a, "(a)  Segment counts"), (b, "(b)  Time for 113 segments")]:
        ax.set_title(
            title, loc="left", fontsize=10, pad=12, color=ink, fontweight="bold"
        )
    colors = mpl.colors.LinearSegmentedColormap.from_list(
        "heat", ["#ffffff", "#b1dbd6", "#388d98", "#124b6a"]
    )
    a.pcolormesh(
        np.arange(7) - 0.5,
        np.arange(8) - 0.5,
        np.log1p(C),
        cmap=colors,
        edgecolors="#d4e3e4",
        linewidth=0.45,
    )
    a.invert_yaxis()
    for (i, j), n in np.ndenumerate(C):
        if n:
            a.text(
                j,
                i,
                str(n),
                ha="center",
                va="center",
                color="white" if n > 28 else ink,
                fontsize=8.6,
                fontweight="bold",
            )
    a.set(
        xticks=np.arange(6),
        xticklabels=groups[:-1],
        yticks=np.arange(7),
        yticklabels=groups,
        xlabel="Support size (loss < 1 mm)",
        ylabel="Exact support size",
    )
    a.set_xticks(np.arange(5) + 0.5, minor=True)
    a.set_yticks(np.arange(6) + 0.5, minor=True)
    a.grid(which="minor", color="#d4e3e4", lw=0.55)
    a.tick_params(which="minor", length=0)
    values = [
        x
        for x in table(folder, "timing")
        if x["group"] == "hard" and x["method"] != "G4"
    ]
    b.set(
        xlim=(0, 1.49),
        ylim=(-0.6, 3.6),
        xticks=np.arange(0, 1.3, 0.3),
        yticks=range(4),
        yticklabels=[v["method"] for v in values],
        xlabel="Total time (s)",
    )
    b.invert_yaxis()
    b.grid(axis="x", color="#d9e2e4", lw=0.55)
    for j, r in enumerate(values):
        x = float(r["median_s"])
        b.barh(j, x, height=0.45, color=teal if j == 2 else blue, zorder=2)
        b.text(x + 0.035, j, f"{x:.3f}", va="center", fontsize=8.3)
    save(fig, dest, "evidence")


if __name__ == "__main__":
    render(*map(Path, sys.argv[1:]))
