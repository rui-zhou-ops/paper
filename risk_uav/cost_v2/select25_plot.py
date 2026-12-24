"""Reproducible vector plot from aggregate observations, no video imagery."""

from argparse import ArgumentParser
from pathlib import Path

from capacity import read


def figure(folder):
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 465" width="1080" height="465" role="img">',
        '<title>选择后校准与自动量下降</title><rect width="1080" height="465" fill="white"/>',
        '<g font-family="Arial, Microsoft YaHei, Noto Sans CJK SC, sans-serif">',
    ]
    ink = "#143147"
    a = "#26749a"
    b = "#b14425"
    c = "#166550"
    gray = "#596b7a"

    def label(x, y, t, size=15, col=ink, weight=400, anchor="start"):
        out.append(
            f'<text x="{x}" y="{y}" fill="{col}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}">{t}</text>'
        )

    def bar(x, y, w, h, col):
        out.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{col}" rx="2"/>'
        )

    label(32, 39, "A   同一批初选连接的失败率", 21, ink, 700)
    label(32, 69, "43 条初选连接保持不变，只比较风险估计", 15, gray)
    v = {
        z["stage"]: z
        for z in read(folder / "selection.csv")
        if z["node"] == "all" and z["model"] == "RSP"
    }
    for i, (name, stage, field, col) in enumerate(
        [
            ("实际", "initial", "observed_loss", c),
            ("校准前", "initial", "predicted_loss", a),
            ("校准后", "repriced", "predicted_loss", b),
        ]
    ):
        p = float(v[stage][field])
        y = 135 + i * 80
        label(35, y, name, 16)
        bar(116, y - 20, 1340 * p, 26, col)
        label(125 + 1340 * p, y, f"{p:.2%}", 16, col, 700)
    out.append(
        '<path d="M250 92V329" stroke="#163047" stroke-width="1.6" stroke-dasharray="4 4"/>'
    )
    label(250, 353, "10% 预算", 15, ink, 500, "middle")
    bar(524, 25, 1, 406, "#ccd6df")
    label(550, 39, "B   各批初选和重新放行数量", 21, ink, 700)
    label(550, 69, "蓝色为初选，红色为校准后重新放行", 15, gray)
    rows = [r for r in read(folder / "diagnostics/transfer.csv") if r["model"] == "RSP"]
    for i, z in enumerate(rows):
        y = 107 + 67 * i
        label(550, y + 20, "第 " + z["node"] + " 批", 16)
        for j, (key, col) in enumerate([("outer_n", a), ("remaining", b)]):
            n = int(z[key])
            bar(632, y + j * 23, n * 10, 16, col)
            label(641 + n * 10, y + j * 23 + 14, n, 15, col, 700)
    label(32, 402, "实际有 2 条未确认，另外 41 条直接支持。", 16, ink, 600)
    label(550, 402, "校准后放弃了 2 条未确认和 40 条正确连接。", 16, ink, 600)
    label(
        32,
        439,
        "节点 25 补充 L   /   仅开发数据   /   RS 初选与 RSP 重选   /   主方案 RSPG 在本例中保留相同的 1 条",
        15,
        gray,
    )
    return "\n".join([*out, "</g>", "</svg>", ""])


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, required=True)
    folder = p.parse_args().report
    with (folder / "selection.svg").open("x", encoding="utf-8", newline="\n") as f:
        f.write(figure(folder))
