"""Render the public aggregate comparison. No network or individual records."""

import json
from space19d_check import rows, P, check


def build():
    check()

    def collect(name, fields):
        return [[r[f] for f in fields.split()] for r in rows(name)]

    data = collect(
        "online",
        "group tol_um series method count certified size_sum shorter fallback reuse width_max minimal",
    )
    times = collect(
        "timing", "group tol_um series method median_s path_median_ms path_p90_ms"
    )
    for a, b in zip(data, times, strict=True):
        assert a[:4] == b[:4]
        a.extend(b[4:])
    caps = collect("accuracy", "group method pass1000 pass10000 pass100000 max_U")
    body = template.replace(
        "DATA_ARRAY", json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    ).replace("CAP_ARRAY", json.dumps(caps, separators=(",", ":")))
    (P / "index.html").write_text(body, encoding="utf8", newline="\n")


template = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>19D　支撑点数与计算代价</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f7;color:#152e40;font:16px/1.6 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1140px;margin:auto;padding:4vw 3vw}h1{font-size:clamp(26px,4vw,44px);margin:4px 0}h2{font-size:20px;margin:0 0 12px}
small,footer{color:#465e6b}header{border-top:5px solid #164560;padding:18px 0}header strong{color:#036e68;letter-spacing:2px}
section,nav{background:white;border:1px solid #d5e0e5;border-radius:12px;margin:14px 0;padding:20px;overflow:auto}
nav{display:flex;align-items:center;gap:16px;flex-wrap:wrap}select{font:inherit;padding:5px 12px;border:1px solid #91acb7;border-radius:6px;color:inherit}
table{border-collapse:collapse;font-size:14px;width:100%;white-space:nowrap;text-align:right}
td,th{padding:9px 8px;border-bottom:1px solid #e3ebed}td:first-child,th:first-child{text-align:left}
th{background:#f1f5f8;color:#456075}tr:hover{background:#f5faf9}.bar{min-width:100px;position:relative}
.bar i{height:4px;display:block;border-radius:2px;margin-top:3px;background:#007d77}.bar.time i{background:#af541e}
p{margin:8px 0}.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:16px}.pair section{margin:0}
#n{font-weight:700;color:#056a60;margin-left:auto}b{color:#006f69}.wide{background:#143d51;color:#fff}.wide b{color:#9be7db}
</style><main>
<header><strong>V2X-Seq SPD　/　数学优化　/　19D</strong>
<h1>多少个位置足以确定拟合误差？</h1>
固定机位四个开发路口 · 已知参考 · 速度 30 m/s · 加速度 8 m/s²
<p><small>容差衡量完整最优半径与支撑集最优半径的差。所有方案读取整段。点数只计最终支撑，耗时包含核验与回退。</small></p></header>
<nav><label>分组 <select id="group"></select></label><label>严格小于 <select id="tol"><option value="1000">1 毫米</option><option value="10000">10 毫米</option><option value="100000">100 毫米</option></select></label><span id="n" aria-live="polite"></span></nav>
<section><h2>原计划　完整任务</h2><div id="main"></div><small>绿色为输出位置总数，橙色为三轮总用时的中位数。每表每列独立缩放。D5 先全解，回用表示没有通过四点核验，改交原完整解。</small></section>
<section><h2>事后追加　一次全解后依次核验前缀</h2><div id="extra"></div><small>D7 和 D0 在新一组成对计时中比较。最少数只在 1 毫米档核对。时间为单机预热后结果。</small></section>
<section><h2>只看曾经选出的至多四点</h2><div id="cap"></div><small>事后按目标值差判定，允许使用完整答案核查。与上面的运行时证明不同。D6 是历史能力上限。最大差上界按全部选集计算，切换容差只改变达标数。</small></section>
<div class="pair"><section class="wide"><h2>固定分组　113 段为什么需要更多点</h2>
<p>联合约束下，101 段需四点，11 段需五点，1 段需六点。<b>只保留加速度限制</b>时，逐段最少数相同。只限速时，107 段为空集，6 段为两点。</p>
<p>最短连续窗口的中位数为 5，最长为 36。78 段可装进连续六个位置，35 段需要更宽的窗口。</p></section>
<section><h2>固定分组　D7 多选的 86 段</h2>
<p><b>76 段</b>选到历史最少数量时已经足够，修正后的下界还不够紧。</p><p><b>10 段</b>同样数量的排序前缀没有达到精度。事后检查发现其中 7 段可在最终集合内换点，3 段必须另找位置。</p>
<small>均为严格小于 1 毫米的事后诊断，与上方筛选无关。</small></section></div>
<footer><p>2026-12-28 · 加载本文件无需联网。06、16 未使用。未评价定位改进、身份错误或人工节省。</p></footer>
<script>
const entries=DATA_ARRAY,caps=CAP_ARRAY;
const labels=[['all','四路口合并'],['08','路口 08'],['09','路口 09'],['10','路口 10'],['13','路口 13'],['long','原较长组'],['hard','需要超过三点'],['rest','至多三点'],['near','公式不紧但三点够'],['equal','公式取等'],['fixed','必要单点足够'],['pack','需要位置组'],['hard4','最少四点'],['hard56','最少五或六点']];
const names=['直接全解','均匀四点','运动超额','首尾扩充','解析起步','全解后选四点','最难四点','全解后前缀'];
const el=id=>document.getElementById(id),num=v=>(+v).toLocaleString('zh-CN'),name=m=>m+'　'+names[+m[1]];
const bar=(v,max,text,cls='')=>'<td class="bar '+cls+'">'+text+'<i style="width:'+100*v/Math.max(1e-9,max)+'%"></i></td>';
function table(id,head,body){el(id).innerHTML='<table><thead><tr><th>'+head.join('</th><th>')+'</th></tr></thead><tbody>'+body.join('')+'</tbody></table>'}
function draw(){
 let g=el('group').value,t=el('tol').value;
 for(let id of ['main','extra']){
 let a=entries.filter(r=>r[0]===g&&r[1]===t&&r[2]===id);
 el('n').textContent=num(a[0][4])+' 段';
 const max=i=>Math.max(...a.map(r=>+r[i]));
 table(id,['方法','证成','输出点数','缩短段数','回退或回用','达最少数','最大界差 μm','总秒','段 P90 ms'],a.map(r=>'<tr><td>'+name(r[3])+'</td><td>'+num(r[5])+'</td>'+bar(r[6],max(6),num(r[6]))+'<td>'+num(r[7])+'</td><td>'+num(+r[8]+ +r[9])+'</td><td>'+(r[11]?num(r[11]):'—')+'</td><td>'+num(r[10])+'</td>'+bar(r[12],max(12),(+r[12]).toFixed(3),'time')+'<td>'+(+r[14]).toFixed(2)+'</td></tr>'));
 }
 const n=+entries.find(r=>r[0]===g)[4],i=['1000','10000','100000'].indexOf(t)+2;
 table('cap',['方法','事后达标','比例','最大差上界 mm'],caps.filter(r=>r[0]===g).map(r=>'<tr><td>'+name(r[1])+'</td><td>'+num(r[i])+'</td>'+bar(r[i],n,(100*r[i]/n).toFixed(1)+'%')+'<td>'+(r[5]/1000).toFixed(3)+'</td></tr>'));
}
for(let [k,s] of labels)el('group').add(new Option(s,k));
el('tol').onchange=el('group').onchange=draw;draw();
</script></main></html>"""

if __name__ == "__main__":
    build()
