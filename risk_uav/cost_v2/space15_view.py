"""Self-contained public comparison. No external scripts or private coordinates."""

from pathlib import Path
import csv

P = Path(__file__).resolve().parent / "results/space15"


def table(s):
    return list(
        csv.DictReader((P / (s + ".csv")).read_text(encoding="utf8").splitlines())
    )


def render():
    combo = table("combo")
    names = {
        "interval": "全区间",
        "prefix": "前缀",
        "milp": "HiGHS",
        "interval_reduced": "压缩区间",
        "prefix_reduced": "压缩前缀",
    }
    screens = table("screen")
    sets = [
        (
            "只计离散求解",
            combo,
            "core",
            "对同一批矛盾求最少超限数，共 33 条分段预算曲线。",
        ),
        (
            "加上构造与复核",
            combo,
            "total",
            "加入生成矛盾、有理数检查、坐标重建和运动复核。",
        ),
        (
            "全部原段",
            screens,
            "wall",
            "从 1,141 段开始，使用共同的二阶锥初筛与坐标重建流程，四种算法都复原了所有预算结果。",
        ),
    ]
    tabs, panels = "", ""
    for i, (label, records, field, desc) in enumerate(sets):
        tabs += f'<input type="radio" name="metric" id="r{i}" {"checked" if i==2 else ""}><label for="r{i}">{label}</label>'
        a = [
            (r["method"], float(r[field]))
            for r in records
            if r.get("group", "all") == "all" and r.get("scope", "all") == "all"
        ]
        maximum = max(x for _, x in a)
        rows = "".join(
            f'<div class="line"><span>{names[n]}</span><div><b class="{n}" style="width:{x/maximum*100:.4f}%"></b></div><strong>{x:.4f} 秒</strong></div>'
            for n, x in sorted(a, key=lambda k: k[1])
        )
        panels += f'<div id="p{i}" class="pane"><p>{desc}</p>{rows}</div>'
    cases = ""
    for k in range(6):
        cells = ""
        for i in range(16):
            z = i >= k * 3 and (i - k * 3) % 6 == 3
            cut = i > 0 and i % 3 == 0 and i <= k * 3
            cells += f'<span class="{"bad" if z else ""} {"cut" if cut else ""}">{i+1}</span>'
        cases += f'<div class="example"><strong>切 {k} 处</strong><div>{cells}</div><strong>{(6-k)//2} 次</strong></div>'
    return (
        """<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>第十五阶段 · 求解器比较与局部检查的盲区</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;max-width:980px;font:16px/1.65 system-ui,"Microsoft Yahei",sans-serif;color:#173044;background:#f5f6f4;padding:4vw 3vw}h1,h2{line-height:1.35;letter-spacing:-.02em}h1{font-size:clamp(25px,4vw,40px)}h2{font-size:22px;margin-top:0}section{background:white;border:1px solid #dfe6e9;border-radius:16px;margin:24px 0;padding:clamp(16px,3vw,32px)}header{letter-spacing:.1em;font-weight:700;color:#076d62}input{position:absolute;opacity:0}label{display:inline-block;cursor:pointer;padding:6px 12px;border:1px solid #aebdc0;font-size:15px;border-radius:6px;margin:3px}input:focus-visible+label{outline:2px solid #ad4625}input:checked+label{background:#153649;color:white}.pane{display:none;margin-top:18px;min-height:222px}#r0:checked~#p0,#r1:checked~#p1,#r2:checked~#p2{display:block}.line{display:grid;grid-template-columns:5em 1fr 6em;align-items:center;margin:13px 0;gap:6px}.line div{background:#edf0f4;border-radius:5px}.line strong{text-align:right;font-variant-numeric:tabular-nums}b{display:block;background:#67849a;height:18px;border-radius:5px}b.prefix,b.prefix_reduced{background:#067467}.example{display:grid;grid-template-columns:55px 1fr 46px;gap:10px;text-align:center;margin:7px 0;font-size:14px}.example div{display:grid;grid-template-columns:repeat(16,1fr);gap:3px}.example span{background:#e2eeec;border-radius:3px;font-variant-numeric:tabular-nums}.example .bad{background:#a8381c;color:white}.example .cut{border-left:4px solid #193a4b}small{display:block;color:#4f646e}em{font-style:normal;color:#a8381c;font-weight:600}.scroller{overflow-x:auto}.scroller>div{min-width:620px}p:last-child{margin-bottom:0}</style>
<header>V2X-SEQ SPD　/　路线 A　/　15</header>
<h1>求解越快，整条流程就越快吗？</h1>
<p>四个开发路口，共 58,946 个配对位置。切开轨迹可解除跨切口的运动限制。我们算的是给定切口预算下，不管怎样安排轨迹还会有多少位置超出误差阈值。</p>
<section><h2>01　同一个问题，三种计时范围</h2>"""
        + tabs
        + panels
        + """
<small>各图均从零开始，以本图最慢值为满格。五轮总时间的中位数。前两图计算 121 个预算，第三图另做全量初筛并使用不同的坐标重建流程。计时不含读取视频、检测、跟踪和读写磁盘。</small>
<p>三种离散算法得出的最优次数都正确。两种动态规划共享切口压缩后，全流程均约 6.06 秒。初筛本身就需要约 5.14 秒。</p></section>
<section><h2>02　为什么只看三个位置会漏判？</h2><header>数学构造　·　0.1 秒采样　·　16 个位置</header>
<p>这组数据里，560 种三点组合各自都有合规解。把所有位置放到同一条轨迹里，至少需要 5 个切口才能全部达标。下图每行是一种最优安排，深色竖线表示切口，<em>红底编号</em>是超限位置，右边是最少超限次数。</p><div class="scroller"><div>"""
        + cases
        + """</div></div>
<p>每次切开都从原来的间隙中选择。超限位置仍在时间线上，段内速度及加速度限制仍有效。</p><small>这是能用有理数复核的反例。它说明计数可能误判，距离阈值却只相差约百分之几毫米。它没有模拟真实路口的误差分布。</small></section>
<small>2026-12-25　开发数据的事后诊断。未使用独立路口。详见 SPACE15.md 和 SPACE15_THEORY.md。</small></html>
"""
    )


if __name__ == "__main__":
    with (P / "index.html").open("x", encoding="utf8", newline="") as f:
        f.write(render())
