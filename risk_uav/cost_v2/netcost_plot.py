"""Plot the matched pilot using aggregate results only."""

from pathlib import Path
from argparse import ArgumentParser
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import pandas as pd

ROOT = Path(__file__).parent / "results/netcost/observed"


def read(name):
    return pd.read_csv(ROOT / (name + ".csv"))


def draw(out):
    if out.exists():
        raise FileExistsError(out)
    ink, grey, teal, blue, orange, pale = (
        "#16334A",
        "#486377",
        "#007767",
        "#33649A",
        "#B2521E",
        "#DFE7EC",
    )
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": ink,
            "font.size": 10.5,
            "xtick.color": grey,
            "ytick.color": ink,
            "axes.labelcolor": grey,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
        }
    )
    t = read("timing").query("layer=='all'").set_index(["arm", "stage"])
    s = read("paired").query("endpoint=='total'").iloc[0]
    c = read("compatibility").iloc[0]
    f = read("followup")
    fig = plt.figure(figsize=(14.2, 7.2))
    label = fig.text
    label(
        0.046,
        0.915,
        "Selective review through final adjudication",
        fontsize=21,
        weight="bold",
    )
    label(
        0.047,
        0.862,
        "NODE 23    /    One reviewer   •   10 matched pairs   •   31 candidate links in each arm   •   Full second pass in a new order",
        color=grey,
        fontsize=11,
    )
    label(
        0.047,
        0.766,
        "A    Active time, including acceptance and rework",
        fontsize=13,
        weight="bold",
    )
    a = fig.add_axes([0.128, 0.487, 0.379, 0.22])
    a.set_axisbelow(True)
    a.set_xlim(0, 380)
    a.grid(axis="x", color=pale)
    a.set_yticks([1, 0], ["Full review", "Selective"])
    a.set_xticks([0, 100, 200, 300], ["0", "100 s", "200 s", "300 s"])
    stages = ["initial", "qa", "redo"]
    for row, key in [(1, "score"), (0, "joint")]:
        left = 0
        for stage, color in zip(stages, [blue, teal, orange]):
            w = t.at[(key, stage), "active_s"]
            a.barh(row, w, left=left, height=0.57, color=color)
            if w > 45:
                a.text(
                    left + w / 2,
                    row,
                    f"{w:.1f}",
                    ha="center",
                    va="center",
                    color="white",
                    weight="bold",
                )
            left += w
        a.text(left + 6, row, f"{left:.1f} s", va="center", weight="bold")
    a.legend(
        handles=[
            Patch(color=k, label=l)
            for k, l in [(blue, "Initial"), (teal, "Acceptance"), (orange, "Rework")]
        ],
        ncol=3,
        frameon=False,
        loc="upper left",
        bbox_to_anchor=(-0.03, -0.18),
        fontsize=10,
    )
    label(
        0.047, 0.332, "Where the observed difference arose", fontsize=11, weight="bold"
    )
    for i, (stage, name) in enumerate(
        zip(stages, ["Initial review", "Acceptance", "Rework"])
    ):
        x = 0.047 + i * 0.161
        diff = t.at[("joint", stage), "active_s"] - t.at[("score", stage), "active_s"]
        label(
            x,
            0.260,
            f"{diff:+.2f} s",
            weight="bold",
            fontsize=15,
            color=[blue, teal, orange][i],
        )
        label(x, 0.219, name, color=grey)
    label(
        0.047,
        0.144,
        "Full-image viewing is already included in each stage.",
        fontsize=10,
        color=grey,
    )
    label(0.56, 0.766, "B    Paired uncertainty", fontsize=13, weight="bold")
    label(
        0.56,
        0.71,
        f"Selective was faster in {int(s.faster)} of 10 pairs.    Exact two-sided p = {s.p:.2f}",
        fontsize=10.5,
    )
    b = fig.add_axes([0.57, 0.544, 0.37, 0.103])
    b.set_xlim(0, 1.86)
    b.set_ylim(-1, 1)
    b.set_yticks([])
    b.set_xticks([0.25, 0.5, 1, 1.5], ["0.25", "0.50", "1.00", "1.50"])
    b.axvline(1, color=grey, ls="--", lw=1.35)
    b.hlines(0, c.lower95, c.upper95, color=teal, lw=3)
    b.vlines([c.lower95, c.upper95], -0.18, 0.18, color=teal, lw=2)
    b.scatter([c.ratio], [0], s=88, color=teal, zorder=4)
    for x in [c.lower95, c.ratio, c.upper95]:
        b.text(x, 0.47, f"{x:.3f}", ha="center", color=teal, weight="bold")
    label(
        0.56,
        0.463,
        "Time ratio (selective / full) with a 95% interval under a common",
        fontsize=9.5,
        color=grey,
    )
    label(
        0.56,
        0.434,
        "multiplicative effect. A ratio of 1 indicates equal time.",
        fontsize=9.5,
        color=grey,
    )
    label(0.56, 0.349, "C    Original reference coverage", fontsize=13, weight="bold")
    h = fig.add_axes([0.686, 0.177, 0.240, 0.125])
    h.set_xlim(0, 1)
    h.set_xticks([])
    h.set_yticks([1, 0], ["Identity labels", "Selected links"])
    for k, group in [(1, "all"), (0, "selected")]:
        v = f.query("subset==@group and rule=='original'")
        n = int(v.relations.sum())
        agree = int(v.agree.sum())
        unknown = int(v.unknown.sum())
        assert agree + unknown == n
        h.barh(k, 1, height=0.66, color=pale)
        h.barh(k, agree / n, height=0.66, color=ink)
        h.text(
            0.5 * agree / n,
            k,
            f"{agree}/{n} supported",
            va="center",
            ha="center",
            color="white",
            fontsize=9.5,
            weight="bold",
        )
        h.text(
            0.5 + 0.5 * agree / n,
            k,
            f"{unknown} open",
            ha="center",
            va="center",
            fontsize=9.5,
        )
    label(
        0.56,
        0.112,
        "Open cases lack strict identity support. Acceptance was by the same reviewer.",
        fontsize=9.1,
        color=grey,
    )
    label(
        0.047,
        0.039,
        "Times cover on-page work only. The pair-level analysis compares the combined workflow. Quality non-inferiority was not tested.",
        color=grey,
        fontsize=9.3,
    )
    fig.savefig(out, dpi=155, bbox_inches="tight", pad_inches=0.33)
    plt.close(fig)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    draw(p.parse_args().out)
