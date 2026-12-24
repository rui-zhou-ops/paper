"""25N. Self-contained SVG for observed counts and a post hoc bound."""

from argparse import ArgumentParser
from pathlib import Path

from capacity import read


def figure(folder):
    s = [
        r
        for r in read(folder / "summary.csv")
        if r["method"] == "ERW" and r["node"] != "all"
    ]
    z = [
        r
        for r in read(folder / "posthoc/batch.csv")
        if r["node"] == "19" and int(r["k"]) >= 110
    ]
    ink = "#153447"
    muted = "#466475"
    accent = "#00766d"
    red = "#ae4021"
    items = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 560" role="img" aria-labelledby="title desc">',
        '<title id="title">节点 25 补充 N 的开发结果与事后上界</title>',
        '<desc id="desc">主方案前三批数量不足，第四批风险超标。第 19 批即使在宽松条件下选到 116 条，也至少 15 条未通过，只允许 11 条。</desc>',
        '<rect width="1080" height="560" fill="#f3f7f8"/>',
        '<g font-family="Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif">',
    ]

    def text(x, y, value, size=16, color=ink, bold=400, anchor="start"):
        items.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{bold}" fill="{color}" text-anchor="{anchor}">{value}</text>'
        )

    def line(x, y, x2, y2, color, width=1):
        items.append(
            f'<path d="M{x} {y} L{x2} {y2}" stroke="{color}" stroke-width="{width}"/>'
        )

    text(32, 44, "节点 25 补充 N　｜　数量和严格风险要同时过线", 26, ink, 700)
    text(
        32,
        76,
        "仅用原四批开发数据。左侧为封存后核对的结果，右侧为已知答案的数学分析。",
        17,
        muted,
    )
    for x in (24, 550):
        items.append(
            f'<rect x="{x}" y="101" width="506" height="431" rx="11" fill="white"/>'
        )
    text(48, 140, "主方案 ERW　实际放行", 21, ink, 700)
    text(48, 174, "横条为自动量，竖线为该批至少所需数量", 16, muted)
    text(48, 212, "批次", 15, muted)
    text(130, 212, "自动量 / 数量线", 15, muted)
    text(490, 212, "严格风险", 15, muted, anchor="end")
    for i, r in enumerate(s):
        y = 250 + i * 60
        n, t = int(r["auto"]), int(r["fixed"]) + 1
        risk = float(r["risk"])
        text(50, y + 5, r["node"], 18, ink, 700)
        line(103, y, 357, y, "#e9eff0", 14)
        line(103, y, 103 + n * 2.05, y, accent, 14)
        x = 103 + t * 2.05
        line(x, y - 13, x, y + 13, ink, 3)
        text(105, y - 12, f"{n} / {t}", 15, ink, 600)
        text(490, y + 5, f"{risk:.2%}", 18, red if risk > 0.1 else accent, 700, "end")
    text(48, 499, "前三批数量不足，第 22 批超过 10%。", 17, ink, 600)
    text(575, 140, "第 19 批　事后放宽选边条件", 21, ink, 700)
    text(575, 174, "严格未通过数", 16, muted)
    text(730, 174, "●  最少未通过", 16, red, 600)
    text(883, 174, "━  允许上限", 16, accent, 600)

    def point(k, f):
        return (613 + 28 * (k - 110), 426 - 13 * (f - 10))

    for f in (10, 15, 20, 25):
        a, y = point(110, f)
        line(a, y, 1010, y, "#dde7e9")
        text(599, y + 5, f, 14, muted, anchor="end")
    x = point(116, 10)[0]
    line(x, 205, x, 444, "#9eacb3", 2)
    text(x + 7, 216, "数量线 116", 15, ink)
    for row in z:
        k, f, u = map(int, (row["k"], row["minimum_failed"], row["allowed"]))
        a, y = point(k, f)
        b, v = point(k, u)
        items.append(f'<circle cx="{a}" cy="{y}" r="4.5" fill="{red}"/>')
        line(b - 11, v, b + 11, v, accent, 4)
        if k % 2 == 0:
            text(a, 465, k, 14, muted, anchor="middle")
        if k == 116:
            for level, val, color in ((y, 15, red), (v, 11, accent)):
                text(a + 10, level - 6, val, 16, color, 700)
    text(575, 499, "自动量达到 116 条时，至少超出 4 条。", 17, ink, 600)
    return "\n".join([*items, "</g></svg>", ""])


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--report", type=Path, required=True)
    folder = p.parse_args().report
    with (folder / "overview.svg").open("x", encoding="utf8", newline="\n") as f:
        f.write(figure(folder))
