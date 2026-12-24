"""25M. Regenerate the summary figure with the standard library."""

from argparse import ArgumentParser
from pathlib import Path

from capacity import read


def figure(rows):
    order = ["A", "AS", "AT", "AST", "P", "PS", "PT", "PST", "C", "CS", "CT", "CST"]
    ink = "#183149"
    teal = "#087568"
    hot = "#b94924"
    faint = "#53677a"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="770" viewBox="0 0 1080 770" role="img">',
        "<title>节点 25 补充 M　四批开发数据的自动复接与严格风险</title>",
        '<rect width="1080" height="770" fill="white"/>',
        '<g font-family="Segoe UI, Microsoft YaHei, Noto Sans CJK SC, sans-serif">',
    ]

    def text(x, y, s, size=17, color=ink, anchor="start", bold=False):
        weight = 700 if bold else 400
        svg.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'
        )

    def rect(x, y, w, h, color):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')

    text(38, 47, "自动复接数量与严格风险", 28, bold=True)
    text(38, 82, "四批已有开发数据  /  2,181 个断点  /  每批均需单独验收", 17, faint)
    for x, label in [
        (38, "模型"),
        (190, "自动复接数量"),
        (696, "未通过 / 自动"),
        (855, "合并风险"),
        (958, "逐批风险"),
    ]:
        text(x, 131, label, 16, faint)
    for i, m in enumerate(order):
        y = 172 + i * 40 + (i // 4) * 14
        if i % 4 == 0:
            rect(30, y - 25, 1018, 1, "#ccd6df")
            text(38, y + 6, ["独立", "保序", "分步"][i // 4], 17, faint)
        if m in ("CST", "P"):
            rect(95, y - 18, 949, 34, "#f0f5f8")
        g = {r["node"]: r for r in rows if r["method"] == m}
        n, f = (int(g["all"][k]) for k in ("auto", "failed"))
        text(100, y + 6, m, 18, bold=m in ("CST", "P"))
        rect(190, y - 7, n * 1.76, 14, "#326492")
        text(813, y + 6, f"{f} / {n}", 18, ink, "end")
        text(
            930,
            y + 6,
            f"{f / n:.2%}" if n else "—",
            18,
            teal if 10 * f <= n else hot,
            "end",
            True,
        )
        for j, node in enumerate(("19", "20", "21", "22")):
            a, b = (int(g[node][k]) for k in ("auto", "failed"))
            color = "#c0cad2" if not a else teal if 10 * b <= a else hot
            rect(960 + 20 * j, y - 7, 14, 14, color)
    svg.append(
        '<path d="M656.4 146 V665" stroke="#586c80" stroke-dasharray="5 5" stroke-width="2"/>'
    )
    text(656, 130, "265", 16, ink, "middle", True)
    text(
        38,
        704,
        "虚线为合并数量下限。右侧色块依次为第 19、20、21、22 批，仅表示各批风险。",
        16,
        faint,
    )
    for x, color, label in [
        (38, teal, "≤10%"),
        (161, hot, "超过 10%"),
        (319, "#c0cad2", "无自动复接"),
    ]:
        rect(x, 731, 14, 14, color)
        text(x + 24, 744, label, 16, faint)
    text(501, 744, "S 加入场景特征    T 进行概率校准    CST 为预定主方案", 16, ink)
    return "\n".join(svg + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, required=True)
    r = p.parse_args().report
    with (r / "overview.svg").open("x", encoding="utf8", newline="\n") as f:
        f.write(figure(read(r / "summary.csv")))
