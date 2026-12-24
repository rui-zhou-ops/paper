"""Draw the development decision plane and fixed-quota bounds from public tables."""

from argparse import ArgumentParser
from pathlib import Path

from capacity import RESULTS, read


def figure(folder):
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 490" width="1100" height="490" role="img">',
        "<title>开发结果与固定数量下的最少严格未通过数</title>",
        '<rect width="1100" height="490" fill="#fff"/>',
        '<g font-family="Arial, Microsoft YaHei, Noto Sans CJK SC, sans-serif">',
    ]
    ink = "#162f45"
    muted = "#4b6172"
    red = "#b13d20"
    green = "#106b56"
    blue = "#20639c"

    def label(x, y, t, color=ink, size=15, anchor="start", weight=400):
        out.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{t}</text>'
        )

    def line(x, y, u, v, c="#dae3e7", dash="none"):
        out.append(
            f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{c}" stroke-width="1.4" stroke-dasharray="{dash}"/>'
        )

    label(34, 38, "A   自动复接量与实测严格风险", size=21, weight=700)
    label(665, 38, "B   原逐视频配额下的未通过数", size=21, weight=700)
    label(34, 68, "四批合并   /   浅蓝圆点为 K 其余消融和附加对照", muted)
    label(665, 68, "主方案 216 条   /   下三行为事后最小值", muted)

    def x(n):
        return 70 + 1.31 * n

    def y(p):
        return 402 - 880 * p

    out.append(
        f'<rect x="{x(265)}" y="{y(0.10)}" width="{1.31 * 135}" height="88" fill="#d8f3e9"/>'
    )
    for n in range(0, 401, 100):
        line(x(n), 95, x(n), 402)
        label(x(n), 426, n, muted, 14, "middle")
    for p in range(0, 36, 5):
        line(70, y(p / 100), 594, y(p / 100))
        label(58, y(p / 100) + 5, f"{p}%", muted, 14, "end")
    line(x(265), 95, x(265), 402, green, "6 4")
    line(70, y(0.1), 594, y(0.1), green, "6 4")
    label(505, 355, "联合目标区", green, 16, "middle", 700)
    label(505, 378, "≥265 条且 ≤10%", green, 14, "middle")
    label(330, 461, "自动复接数（条）", muted, 16, "middle")

    def dot(n, p, name, dx, dy, color):
        u, v = x(n), y(p)
        out.append(
            f'<circle cx="{u}" cy="{v}" r="{6 if name else 5}" fill="{color}" stroke="white" stroke-width="1.2"/>'
        )
        if name:
            label(u + dx, v + dy, name, color, 15, "start", 700)

    a = {r["method"]: r for r in read(folder / "summary.csv") if r["node"] == "all"}
    for m in sorted(a, key=lambda k: k in ("base", "ESAM")):
        q = a[m]
        tag, dx, dy, c = {
            "base": ("K base", 12, 3, blue),
            "ESAM": ("K 主方案", 10, -10, red),
        }.get(m, ("", 0, 0, "#7ca7c9"))
        dot(int(q["auto"]), float(q["risk"]), tag, dx, dy, c)
    for r in read(RESULTS / "netcost/analysis/summary.csv"):
        if r["node"] == "all" and r["method"] in ("score", "fixed2"):
            fixed = r["method"] == "fixed2"
            dot(
                int(r["auto"]),
                float(r["strict"]),
                "固定两帧" if fixed else "简单排序",
                -75,
                -9,
                ink,
            )
    for r in read(RESULTS / "motion25/summary.csv"):
        if r["node"] == "all" and r["method"] == "scene_RT":
            dot(int(r["auto"]), float(r["risk"]), "J scene_RT", -107, 17, ink)
    line(625, 25, 625, 460)
    r = next(
        z
        for z in read(folder / "joint/goals.csv")
        if z["node"] == "all" and z["method"] == "ESAM"
    )
    for i, (k, t) in enumerate(
        [
            ("observed", "实际选择"),
            ("budget_floor", "保留候选图与逐段预测预算"),
            ("graph_floor", "保留候选图，放开预测预算"),
            ("eligible_floor", "全部合格边，放开预测预算"),
        ]
    ):
        v = int(r[k])
        top = 128 + 76 * i
        label(665, top - 9, t)
        out.append(
            f'<rect x="665" y="{top}" width="{v * 7.5}" height="24" rx="2" fill="{red if i == 0 else blue}"/>'
        )
        label(676 + v * 7.5, top + 18, str(v), ink, 17, "start", 700)
        line(822.5, top - 4, 822.5, top + 30, green, "3 2")
    label(665, 425, "绿色虚线为 216 条最多允许的 21 条未通过", green)
    label(665, 456, "每段数量不变，允许重新选择具体连接。", muted)
    return "\n".join([*out, "</g>", "</svg>", ""])


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, required=True)
    folder = p.parse_args().report
    with (folder / "decisions.svg").open("x", encoding="utf-8", newline="\n") as f:
        f.write(figure(folder))
