"""Standalone offline report from the public tables."""

from pathlib import Path
import csv

P = Path(__file__).resolve().parent / "results/space17"


def read(name):
    with (P / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def render():
    h = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>四点能代表整段吗 · 阶段 17</title>
<style>
*{box-sizing:border-box}body{max-width:1000px;margin:auto;padding:4vw 3vw;background:#f1f4f1;color:#16374a;font:16px/1.65 system-ui,"Microsoft YaHei",sans-serif}
header{color:#056b5b;font-weight:700;letter-spacing:2px}h1{font-size:clamp(26px,5vw,42px);margin:6px 0}h2{font-size:21px;line-height:1.4;margin-top:0}section{padding:clamp(13px,3vw,28px);margin:20px 0;background:white;border:1px solid #dde4df;border-radius:16px}strong{color:#007366}small{color:#4a6573;display:block}
input{position:absolute;opacity:0}label{font-size:14px;cursor:pointer;padding:5px 11px;border:1px solid #a9b8bc;border-radius:6px;margin:0 4px 6px 0;display:inline-block}
input:checked+label{background:#183a50;color:white}input:focus-visible+label{outline:2px solid #ba4327}
.panel{display:none;margin:15px 0}.bar{display:grid;grid-template-columns: minmax(112px,1fr) 2fr minmax(55px,.5fr);align-items:center;gap:10px;font-size:clamp(12px,2vw,15px);margin:10px 0}.line{height:16px;border-radius:2px;background:#edf1f0;position:relative}.line i,.line b{position:absolute;inset:0 auto 0 0;background:#0a8170;border-radius:2px}.line b{background:repeating-linear-gradient(-50deg,#d59b58,#d59b58 4px,#f7dba8 4px,#f7dba8 8px)}.reading{background:#eff6f3;border-left:4px solid #0a8170;padding:13px 17px}
.tiles{display:flex;gap:9px;flex-wrap:wrap}.tiles div{flex:auto;padding:9px 14px;background:#f1f6f4;border-radius:6px}.tiles b{display:block;font-size:25px}.orange{color:#ae411e}.blue{color:#123d5b}
</style><header>V2X-SEQ SPD · 17</header><h1>四个位置能代表整段轨迹吗？</h1>
<p>考察轨迹满足速度和加速度限制时，最困难的局部组合能在多大程度上反映整段所需的最小距离容差。</p>
<section><h2>01　四个开发路口 · 选哪四点很重要</h2>"""
    css = ""

    def selector(key, txt, first):
        nonlocal css
        css += f"#{key}:checked~.p{key}{{display:block}}"
        return f'<input id="{key}" type="radio" name="{key[0]}" {"checked" if first else ""}><label for="{key}">{txt}</label>'

    def bar(label, lo, hi, maxval):
        return f'<div class="bar"><span>{label}</span><div class="line"><b style="width:{100*hi/maxval:.3f}%"></b><i style="width:{100*lo/maxval:.3f}%"></i></div><span>{lo if lo==hi else str(lo)+"–"+str(hi)}</span></div>'

    x = {r["method"]: r for r in read("accuracy") if r["group"] == "all"}
    panels = ""
    for u, lab in [(1000, "1 毫米"), (10000, "1 厘米"), (100000, "10 厘米")]:
        key = f"a{u}"
        h += selector(key, lab, u == 1000)
        panels += f'<div class="panel p{key}"><small>与整段最优半径相差小于 {lab} 的原段数，分母 1,141</small>'
        for label, v in [
            ("均匀选四点", "uniform"),
            ("按运动矛盾选四点", "chord"),
            ("整段求解后按权重选四点", "dual4"),
            ("最难三点组合", "opt3"),
            ("最难四点组合", "opt4"),
            ("最难五点组合", "opt5"),
        ]:
            n = int(x[v][f"lt{u}um"])
            panels += bar(label, n, n, 1141)
        panels += "</div>"
    h += (
        panels
        + """<small>均匀抽取以观测序号等分。最难组合允许事后寻找。误差指两道优化题答案的差距。</small></section>
<section><h2>02　对所有至少 5 米的阈值，整体要多给多少容差？</h2>
<div class="tiles"><div>连续窗口数<b>3,099,910</b></div><div>差距至少 1 毫米的窗口<b>4,230</b></div><div>来源原段<b>1 条</b></div></div>
<p class="reading">对四路口合计的最少切口，<strong>额外给 2.709 毫米</strong> 已足够。额外给 <b class="orange">2.704 毫米</b> 仍有反例。介于二者之间的精确分界尚未确定。</p>
<p>09 号路口的一条原段造成差异。局部阈值为 9.227 米时，四点检查认为合计 88 处就够，完整轨迹多给 1 毫米后仍需 89 处。</p>
<small>默认 V = 30 m/s、A = 8 m/s²。维持原配对与采样时刻。以上是给定参考的事后诊断，无法用来声明车辆实际定位到了毫米级。</small></section>
<section><h2>03　合成极值 · 100 个时刻可能漏掉多少切口？</h2>
<p>选取局部阈值和整体额外余量。绿色为已构造的下界，斜纹延伸至理论上界。只有一个数字的行已经证明等号。</p>"""
    )
    a = read("bounds")
    panels = ""
    for t in ("10", "20"):
        for cm in ("1", "10", "50", "100"):
            key = f"b{t}_{cm}"
            h += selector(key, t + " 米 ＋ " + cm + " 厘米", t == "10" and cm == "1")
            panels += f'<div class="panel p{key}">'
            for r in a:
                if r["t"] == t and r["cm"] == cm:
                    panels += bar(
                        r["r"] + " 点检查", int(r["lower"]), int(r["upper"]), 50
                    )
            panels += "</div>"
    return (
        h.replace("</style>", css + "</style>")
        + panels
        + """<small>固定 0.1 秒等间隔，允许任意参考序列。上下界针对最坏情况，不能用来预测道路发生频率。</small></section>
<small>2026-12-25　研究阶段 17 · 开发集 08 / 09 / 10 / 13 · 未启用独立验证。</small></html>
"""
    )


if __name__ == "__main__":
    with (P / "index.html").open("x", encoding="utf8", newline="") as f:
        f.write(render())
