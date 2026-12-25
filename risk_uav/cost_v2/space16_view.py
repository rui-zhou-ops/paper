"""Generate an offline comparison from public CSV only. No script requests or remote assets."""

from pathlib import Path
import csv

P = Path(__file__).resolve().parent / "results/space16"


def read(name):
    return list(
        csv.DictReader((P / (name + ".csv")).read_text(encoding="utf8").splitlines())
    )


def render():
    rows = read("robust")
    controls = panels = styles = ""
    for t in (1000, 2000):
        for d in (1, 10, 50, 100):
            j = f"b{t}_{d}"
            styles += f"#{j}:checked~.p{j}{{display:block}}"
            controls += f'<input type="radio" name="b" id="{j}" {"checked" if (t,d)==(1000,50) else ""}><label for="{j}">{t//100} m　±{d} cm</label>'
            a = [x for x in rows if int(x["cm"]) == t and int(x["delta_cm"]) == d]
            series = ["best", "nominal", "worst"]
            colors = ["#007c70", "#173651", "#b94627"]
            curves = ""
            for key, color in zip(series, colors):
                pts = " ".join(
                    f'{60+715*i/(len(a)-1):.2f},{252-206*int(p[key])/int(a[0]["worst"]):.2f}'
                    for i, p in enumerate(a)
                )
                curves += f'<polyline fill="none" stroke="{color}" stroke-width="3" points="{pts}"/>'
            caps = [next(int(p["k"]) for p in a if int(p[key]) == 0) for key in series]
            vals = [int(a[0][key]) for key in series]
            labels = "".join(
                f'<text x="44" y="{257-206*f:.2f}" text-anchor="end">{round(f*vals[-1],1):g}</text><line x1="60" y1="{252-206*f:.2f}" x2="775" y2="{252-206*f:.2f}" stroke="#dce3e8"/>'
                for f in (0, 0.5, 1)
            )
            cards = "".join(
                f'<aside style="border-color:{c}"><b style="color:{c}">{txt}</b><br>不切时超限 <strong>{val}</strong> 次<br>全部达标需切 <strong>{cap}</strong> 处</aside>'
                for c, txt, cap, val in zip(
                    colors, ["最有利", "存档参考", "最不利"], caps, vals
                )
            )
            panels += f'<div class="panel p{j}"><div class="cards">{cards}</div><svg role="img" aria-label="不同切口预算的最少超限次数" viewBox="0 0 810 303"><text x="10" y="21">最少超限次数</text>{labels}{curves}<text x="57" y="275">0</text><text x="400" y="285">切口预算</text><text x="772" y="275">{caps[-1]}</text></svg></div>'
    scenario = read("sensitivity")
    cells = ""
    for v in (20, 30, 40):
        cells += f"<span>速度 {v}</span>"
        for a in (4, 8, 12):
            x = next(
                z
                for z in scenario
                if z["group"] == "all"
                and z["cm"] == "1000"
                and int(z["v"]) == v
                and int(z["a"]) == a
            )
            cells += f'<span class="{"main" if (v,a)==(30,8) else "cell"}">{x["C"]} 处 · {x["F0"]} 次</span>'
    return (
        """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>第十六阶段 · 局部到整体的距离差</title><style>
body{font:16px/1.65 system-ui,"Microsoft YaHei",sans-serif;background:#f0f4f3;color:#153146;max-width:960px;margin:auto;padding:4vw 3vw}header{letter-spacing:.1em;font-weight:700;color:#067467}h1{font-size:clamp(24px,4vw,38px);line-height:1.3}h2{font-size:21px;margin-top:0}section{margin:20px 0;padding:clamp(14px,3vw,30px);border-radius:18px;background:white;border:1px solid #dce3e8}input{position:absolute;opacity:0}label{cursor:pointer;border:1px solid #81959b;padding:5px 10px;display:inline-block;border-radius:6px;margin:3px;font-size:14px}input:checked+label,.main{background:#173651;color:white}input:focus-visible+label{outline:3px solid #b94627}.panel{display:none}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:22px 0}aside{padding:10px;background:#f7f9fa;border-top:4px solid}strong{font-size:1.15em}svg{width:100%;font:16px system-ui;fill:#173651}small{display:block;color:#476173}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:5px;text-align:center;font-size:clamp(12px,2vw,16px)}.grid span{padding:9px 1px;border-radius:5px}.cell{background:#e6f1ee}.accent{color:#b94627} @media(max-width:580px){.cards{gap:4px;font-size:12px}aside{padding:5px}svg{font-size:21px}}
"""
        + styles
        + """</style>
<header>V2X-SEQ SPD　/　四个开发路口　/　16</header><h1>局部可行，整段还差多少？</h1>
<section><h2>01　一个实际漏判案例</h2><p>13 号路口的一个多参考编号原段有 52 个时刻。任取三个位置，22,100 种组合各自都能找到一条符合运动条件的轨迹。当所有位置必须由同一条轨迹解释时，15 米就不够了。</p>
<svg viewBox="0 0 800 178" role="img" aria-label="最难三点需要14.8706米，整段需要15.4026米">
<path d="M45 130H755" stroke="#9aadb3"/><path d="M329 20V130" stroke="#163650" stroke-dasharray="6 5"/><text x="329" y="15" text-anchor="middle">15 m 阈值</text>
<path d="M237 90H615" stroke="#b94627" stroke-width="3"/><text x="448" y="81" text-anchor="middle">差约 0.532 m</text>
<circle cx="237" cy="90" r="8" fill="#007c70"/><circle cx="615" cy="90" r="8" fill="#b94627"/>
<text x="229" y="55" text-anchor="end">最难三点 14.871 m</text><text x="615" y="55" text-anchor="middle">整段 15.403 m</text>
<text x="45" y="157">14.6 m</text><text x="755" y="157" text-anchor="end">15.6 m</text></svg>
<p>1,141 段中，差距至少 1 厘米的有 <strong>22 段</strong>，至少 10 厘米的有 <strong>1 段</strong>。四点检查后无一段达到 1 厘米。这里比较的是原段的最小可行半径。</p></section>
<section><h2>02　参考位置在圆内移动，答案会改变多少？</h2><p>选择原阈值和每个参考点允许移动的最大距离。横轴是允许解除相邻运动约束的次数，纵轴是任何合规轨迹仍无法避免的最少超限次数。</p>
"""
        + controls
        + panels
        + """<small>上、下端均有可达证明。允许每个时刻独立移动，重新求最优。各图采用各自刻度，重合的曲线可能互相遮盖。圆半径是敏感性设置，未测量实际参考偏差。</small></section>
<section><h2>03　改变运动限制</h2><p>固定 10 米阈值。每格依次为全部达标最少切几处、不切时至少超限几次。速度为 m/s，加速度为 m/s²。深色格为原始设置。</p><div class="grid"><span></span><span>加速度 4</span><span>加速度 8</span><span>加速度 12</span>"""
        + cells
        + """</div></section>
<small>2026-12-25　58,946 个配对位置。以上均为已知参考的事后数学诊断，未改变定位器或使用独立路口。</small></html>
"""
    )


if __name__ == "__main__":
    with (P / "index.html").open("x", encoding="utf8", newline="") as f:
        f.write(render())
