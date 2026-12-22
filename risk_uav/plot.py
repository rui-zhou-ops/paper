"""Reproduce the figure from the exported aggregate results."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent / "results"
navy, sea, sand, red, grey = "#17344E", "#097466", "#DEAD54", "#BA442D", "#4A6275"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "text.color": navy,
        "axes.labelcolor": grey,
        "xtick.color": grey,
        "ytick.color": navy,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "svg.fonttype": "none",
    }
)
main = (
    pd.read_csv(BASE / "SORT30_result.csv")
    .query("target=='upper10'")
    .set_index("method")
)
s = pd.read_csv(BASE / "SORT30_fixed_pair_sensitivity.csv")
fig = plt.figure(figsize=(12, 7.6), facecolor="white")
fig.text(
    0.04,
    0.94,
    "UAVDT   /   SORT     •     30-frame gap limit     •     3,356 candidate events",
    weight="bold",
    color=sea,
    fontsize=11,
)
fig.text(
    0.04,
    0.879,
    "Adaptive decisions cut waiting but left more links to review",
    weight="bold",
    fontsize=21,
)
fig.text(
    0.04,
    0.835,
    "Five held-out groups. Thresholds were chosen on separate calibration videos with a 10% target for unverified links.",
    fontsize=10.5,
    color=grey,
)
labels = ["Immediate", "Fixed 2", "Fixed 5", "Fixed 10", "First pass", "Adaptive"]
ax = fig.add_axes([0.15, 0.46, 0.405, 0.263])
bx = fig.add_axes([0.663, 0.46, 0.29, 0.263])
cx = fig.add_axes([0.279, 0.105, 0.658, 0.132])
yy = np.arange(6)
for a in [ax, bx, cx]:
    a.tick_params(length=0, pad=6)
    a.grid(True, axis="x", color="#e3ebf0", lw=0.8)
    a.set_axisbelow(True)
for a in [ax, bx]:
    a.set_yticks(yy, labels if a is ax else [""] * 6)
    a.set_ylim(5.6, -0.6)
ax.get_yticklabels()[-1].set_weight("bold")
ax.set_title("A    Automatic links", loc="left", fontsize=12, pad=16, weight="bold")
bx.set_title(
    "B    Mean extra frames per event", loc="left", fontsize=12, pad=16, weight="bold"
)
ax.barh(yy, main.correct, height=0.54, color=sea, label="Confirmed")
ax.barh(
    yy, main.unknown, left=main.correct, height=0.54, color=sand, label="Unresolved"
)
ax.barh(
    yy,
    main.wrong,
    left=main.correct + main.unknown,
    height=0.54,
    color=red,
    label="ID mismatch",
)
bx.barh(yy, main.mean_wait, height=0.54, color=[navy] * 5 + [sea])
for i, (_, r) in enumerate(main.iterrows()):
    ax.text(r.auto + 8, i, str(int(r.auto)), va="center", fontsize=10)
    bx.text(r.mean_wait + 0.14, i, f"{r.mean_wait:.2f}", va="center", fontsize=10)
ax.set_xlim(0, 555)
bx.set_xlim(0, 9.6)
ax.legend(
    loc="lower left",
    bbox_to_anchor=(-0.02, -0.36),
    ncol=3,
    frameon=False,
    fontsize=9,
    handlelength=1.3,
)
fig.text(
    0.04,
    0.322,
    "C    Change in Brier score after adding two frames of track persistence",
    weight="bold",
    fontsize=12,
)
fig.text(
    0.04,
    0.285,
    "Fixed pair diagnostic. Negative values favor the added information. Bars show 95% cluster bootstrap intervals.",
    fontsize=10,
    color=grey,
)
cx.axvline(0, color=navy, lw=1)
for i, r in enumerate(s[s.model == "presence"].itertuples()):
    cx.plot([r.p025, r.p975], [i, i], color=sea, lw=3)
    cx.scatter(r.vs_initial, i, color=navy, s=42, zorder=5)
cx.set_xlim(-0.032, 0.005)
cx.set_ylim(2.5, -0.5)
cx.set_yticks(
    range(3),
    [
        "Multi-frame rule  (3,335)",
        "Endpoint rule  (3,335)",
        "Both endpoints matched  (2,011)",
    ],
)
fig.text(
    0.04,
    0.025,
    "Unresolved links count against the calibration target. Held-out rates may exceed 10%. No human annotation time was measured.",
    fontsize=9.4,
    color=grey,
)
fig.savefig(BASE / "evidence.png", dpi=140)
fig.savefig(BASE / "evidence.svg")
