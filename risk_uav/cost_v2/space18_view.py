"""Standalone offline research report. Public aggregate tables only."""

from space18_times import rows, P, SITES
from fractions import Fraction
import json

STYLE = """
:root{color-scheme:light dark;--bg:#f4f4ee;--sheet:#fff;--ink:#102f39;--dim:#49616b;--edge:#dde3df;--sea:#007764;--blue:#376ba1;--rust:#a04a18;--soft:#e4f3ee;--wash:#e8edee;--warm:#fff1dc}
@media(prefers-color-scheme:dark){:root{--bg:#0f1b22;--sheet:#162630;--ink:#edf3f5;--edge:#384953;--dim:#bacbd2;--sea:#7aded0;--blue:#96bcfa;--rust:#ffb582;--soft:#21443e;--wash:#314450;--warm:#4b372d}}
*{box-sizing:border-box}body{max-width:1050px;margin:auto;padding:28px;background:var(--bg);color:var(--ink);font:15px/1.62 "Microsoft YaHei",system-ui,sans-serif;font-variant-numeric:tabular-nums}
h1,h2,p,fieldset{margin:0}h1{font-size:clamp(23px,3.6vw,36px);letter-spacing:-.03em;margin:6px 0}h2{font-size:20px;line-height:1.5;margin-bottom:6px}
h2 b,header b{color:var(--sea);letter-spacing:.08em;font-size:13px;margin-right:12px}header{padding:2px 4px 10px}a{color:var(--sea);text-underline-offset:4px}p,footer{color:var(--dim)}footer{font-size:13px;padding:10px}
section{border:1px solid var(--edge);background:var(--sheet);border-radius:14px;padding:22px 24px;margin:14px 0}
fieldset{padding:0;border:0;min-width:0}legend{font-size:13px;color:var(--dim);margin:11px 0 4px;padding:0}.picker{display:flex;gap:5px;flex-wrap:wrap}
label{display:inline-flex;align-items:center;gap:5px;padding:6px 12px;min-height:38px;border-radius:7px;background:var(--wash);cursor:pointer;font-size:14px}
label:has(:checked){background:var(--soft);color:var(--sea);font-weight:700}input{margin:0;accent-color:var(--sea)}
.panel{display:none;margin-top:13px}
.big{font-size:22px;line-height:1.4;color:var(--sea);margin-right:6px}strong{font-weight:700}
.cols{display:grid;grid-template-columns:1.15fr 1fr;gap:28px}.cols>*{min-width:0}.small{font-size:13px;color:var(--dim)}
.bar{display:grid;grid-template-columns:88px 1fr 79px;align-items:center;gap:8px;min-height:30px;font-size:14px}
.bar>span:last-child{text-align:right}.track{height:11px;background:var(--wash);border-radius:3px}.fill{height:100%;border-radius:3px;background:var(--blue)}
strong,.green{color:var(--sea)}.focus .fill{background:var(--sea)}.focus{font-weight:700;color:var(--sea)}
table{width:100%;border-collapse:collapse;font-size:14px;margin:6px 0 10px}th,td{text-align:right;padding:6px 5px;border-bottom:1px solid var(--edge)}
th:first-child,td:first-child{text-align:left}th{color:var(--dim);font-weight:500}.hint{background:var(--soft);padding:9px 12px;border-radius:7px;font-size:14px;margin-top:12px}.warn{background:var(--warm);color:var(--rust)}
.split{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:14px}
.timeline{display:flex;align-items:center;gap:0;margin:16px 5px 10px}.dot{display:block;width:11px;height:11px;border-radius:50%;background:var(--blue)}
.line{height:3px;background:var(--blue);flex:1}.line.double{flex:2;background:var(--rust);height:5px}
.stamp{display:flex;justify-content:space-between;font-size:13px;color:var(--dim)}.prev{color:var(--dim);font-size:13px}
@media(max-width:720px){body{padding:12px}section{padding:16px}.cols,.split{grid-template-columns:1fr;gap:10px}label{padding:6px 9px;min-height:44px}
table{font-size:13px}td,th{padding:6px 3px}.bar{grid-template-columns:79px 1fr 73px;gap:5px;font-size:13px}h2{font-size:18px}}
@media(max-width:380px){body{padding:6px}section{padding:12px}table{font-size:12px}}
@media print{body{background:var(--sheet);padding:0}section{break-inside:avoid}label:not(:has(:checked)){display:none}}
"""


def picker(name, title, choices, body):
    css = []
    labels = []
    panels = []
    for i, (key, label) in enumerate(choices):
        id = f"{name}{i}"
        yes = "checked" if i == 0 else ""
        css.append(f"fieldset:has(#{id}:checked) #p{id}{{display:block}}")
        labels.append(
            f'<label><input type="radio" name="{name}" id="{id}" aria-controls="p{id}" {yes}>{label}</label>'
        )
        panels.append(f'<div class="panel" id="p{id}">{body(key)}</div>')
    return (
        f'<fieldset><legend>{title}</legend><div class="picker">{"".join(labels)}</div><div aria-live="polite">{"".join(panels)}</div></fieldset>',
        "".join(css),
    )


def table(head, body):
    return (
        "<table><thead><tr>"
        + "".join(f'<th scope="col">{t}</th>' for t in head)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in body
        )
        + "</tbody></table>"
    )


def bar(label, w, text, main=False):
    return f'<div class="bar {"focus"if main else ""}"><span>{label}</span><div class="track"><div class="fill" style="width:{w:.4f}%"></div></div><span>{text}</span></div>'


def render():
    def read(name):
        return rows(P / (name + ".csv"))

    styles = [STYLE]

    def choose(*arg):
        markup, css = picker(*arg)
        styles.append(css)
        return markup

    fine = read("precise")

    def support(site):
        v = [
            x
            for x in fine
            if x["site"] == site and x["group"] == "all" and x["end"] == "6"
        ]
        assert len(v) == 3
        cc = [int(x["fail1000"]) for x in v]
        assert all(int(x["open1000"]) == int(x["open10000"]) == 0 for x in v)
        a = table(
            ("检查位置数", "最大差上界", "超过 1 毫米", "超过 1 厘米"),
            [
                (
                    x["start"] + " 点",
                    f"{(int(x['max_high'])+999)//1000/1000:.3f} 毫米",
                    f"{int(x['fail1000']):,}",
                    x["fail10000"],
                )
                for x in v
            ],
        )
        return (
            f'<span class="big">{int(v[0]["windows"]):,}</span> 个六位置窗口'
            + a
            + f'<p class="small">由三点增至四点，有 {cc[0]-cc[1]:,} 个窗口的差距降到 1 毫米以内。增至五点后再减少 {cc[1]-cc[2]:,} 个。</p>'
        )

    section1 = choose(
        "site", "开发路口", [("all", "四路口合计")] + [(s, s) for s in SITES], support
    )
    speeds = read("summary")
    labels = {
        "direct": "原完整优化",
        "reuse": "复用模板",
        "line": "先试常速",
        "screen": "综合筛查",
        "four": "再试四点",
    }

    def times(group):
        suite, t = group
        sel = [x for x in speeds if x["suite"] == suite and x["threshold"] == t]
        v = [x for x in sel if x["site"] == "all"]
        ref = max(float(x["median_ms"]) for x in v)
        measure = "切口" if suite == "cuts" else "拒绝"
        bars = "".join(
            bar(
                labels[x["mode"]],
                100 * float(x["median_ms"]) / ref,
                f"{float(x['median_ms'])/1000:.3f} 秒",
                x["mode"] == "screen",
            )
            for x in v
        )
        data = table(
            ("路口", "任务数", measure + "数", "整窗回退"),
            [
                (x["site"], x["items"], x["answer"], x["whole"])
                for x in sel
                if x["mode"] == "screen" and x["site"] != "all"
            ],
        )
        a, b = v[1], v[3]
        factor = float(b["median_ms"]) / float(a["median_ms"])
        msg = f'综合筛查耗时为复用模板的 {factor:.1%}，十轮中快了 {b["reuse_faster"]} 轮。{int(b["calls"]):,} 次判定有 {int(b["whole"]):,} 次交回完整优化。'
        return f'<div class="cols"><div><span class="big">{int(b["answer"]):,}</span> 次{measure}　<span class="small">耗时取十轮中位数</span>{bars}</div><div>{data}<p class="small">回退数按综合筛查统计。所有方法逐项答案一致。</p></div></div><div class="hint {"warn" if factor>1 else ""}">{msg}</div>'

    section2 = choose(
        "run",
        "测量任务与半径",
        [(("cuts", str(int(s * 10**6))), f"{s} 米") for s in (10, 20, 5, 9.227, 15)]
        + [(("fixed", str(s * 10**6)), f"固定窗 {s} 米") for s in (10, 20)]
        + [(("tight", "minus"), "临界下方"), (("tight", "plus"), "临界上方")],
        times,
    )
    bounds = read("bounds")

    def interval(x, y):
        return x if x == y else x + "–" + y

    def gap(cm):
        def row(r):
            out = [f"{r} 点"]
            for t in (10, 20):
                (a,) = [
                    x
                    for x in bounds
                    if int(x["t"]) == t and int(x["cm"]) == cm and int(x["r"]) == r
                ]
                prev = interval(a["old_low"], a["old_high"])
                now = interval(a["low"], a["high"])
                out.append(
                    f'<span class="prev">{prev} → </span>'
                    + (f"<strong>{now}</strong>" if a["low"] == a["high"] else now)
                )
            return out

        return table(
            ("检查位置数", "10 米阈值", "20 米阈值"), [row(i) for i in (2, 3, 4, 5)]
        )

    section3 = choose(
        "gap",
        "给完整轨迹增加的距离余量",
        [(a, str(a) + " 厘米") for a in (10, 1, 50, 100)],
        gap,
    )
    skips = json.loads((P / "skips.json").read_bytes())

    def grid(j):
        h = [1 + int(i == j) for i in range(5)]
        (x,) = [z for z in skips if z["steps"] == h]
        e = 100 * Fraction(x["radius"])
        text = "满足" if e <= 10 else "超出"
        dot = '<span class="dot"></span>'
        graph = dot + "".join(
            f'<span class="line {"double" if x==2 else ""}"></span>' + dot for x in h
        )
        return f'<div class="timeline" aria-label="各段时长，单位毫秒，{"、".join(str(i*100) for i in h)}">{graph}</div><div class="stamp"><span>0 毫秒</span><span>{100*sum(h)} 毫秒</span></div><div class="hint {"warn"if e>10 else ""}">此类逼近的最优统一界为 <b>{float(e):g} 厘米</b>，{text} 10 厘米预算。</div>'

    section4 = choose(
        "step",
        "把哪个间隔延长至 200 毫秒",
        [(-1, "均为 100 毫秒")] + [(j, f"第 {j+1} 段") for j in range(5)],
        grid,
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>固定机位 · 少量位置能否代表整段轨迹</title>
<style>{"".join(styles)}</style></head><body>
<header><b>V2X-SEQ SPD　 /　固定机位　第 18 阶段</b><h1>少量位置能否代表整段轨迹</h1>
<p>给定参考中心，在速度与加速度限制下求最小的最大偏差。下列距离差衡量局部检查低估了多少，不能直接表示相机定位精度。</p></header>
<section><h2><b>01</b>在真实参考上少检查几个位置，会低估多少</h2>
<p>每个窗口含六个连续位置。检查所有给定大小的组合，取其中最难的一组。保留六个时刻的运动约束。</p>
{section1}</section>
<section><h2><b>02</b>判定答案不变，计算能快多少</h2>
<p>分段时，每解除一处跨时刻运动约束记一个切口。固定窗和临界任务单独判断整窗可行性。柱长在当前组内从零起算。</p>
{section2}</section>
<section><h2><b>03</b>任意参考的最坏情况会少算几刀</h2>
<p>合成问题用 100 个位置，间隔 0.1 秒。下表从第十七阶段推至本阶段。单个数值表示已确定最坏值，区间表示尚未确定。</p>
{section3}<p class="small">每格取所有可能局部切口数中的最坏差值。10 厘米余量下，四点的 24 刀即使限定局部零切口也能达到。</p></section>
<section><h2><b>04</b>五点检查的统一保证怎样随采样改变</h2>
<p>六个位置共五个间隔。用直线加各位置的独立调整，保证任意合规路径都可在指定半径内逼近。</p>
{section4}<p class="small" style="margin-top:10px">只对这类逼近工具证明最优。超过预算时，具体窗口仍可能足够准确。</p></section>
<footer>开发数据　08、09、10、13　 ·　49 个序列　 ·　1,141 条原段　 ·　58,946 个配对位置<br>
<a href="../../SPACE18.md">主报告</a>　<a href="precise.csv">半径差表</a>　<a href="summary.csv">主计时</a>　<a href="thin_summary.csv">追加计时</a>　<a href="bounds.csv">切口界</a>　<a href="skips.json">时间格证据</a></footer>
</body></html>
"""


if __name__ == "__main__":
    (P / "index.html").write_text(render(), encoding="utf8", newline="")
