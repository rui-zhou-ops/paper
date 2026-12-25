"""Offline budget explorer, entirely based on the public aggregate curve."""

from space14_bounds import P, rows
from pathlib import Path
import json, sys


def render():
    d = rows(P / "frontier.csv")
    data = {
        str(t): [int(r["lower"]) for r in d if int(r["threshold"]) == t]
        for t in (10, 20)
    }
    assert all(r["lower"] == r["upper"] for r in d)
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>切开运动约束后，还会有多少次超限？</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#162e43;background:#f0f4f6;font:16px/1.7 system-ui,'Microsoft YaHei',sans-serif}
main{margin:auto;max-width:960px;padding:4vh 4vw}small{letter-spacing:.1em;color:#09685e}h1{font-size:clamp(23px,4vw,33px);line-height:1.35;margin:.4em 0}p{margin:.8em 0}
article{margin:20px 0;background:white;border-radius:16px;border:1px solid #dce6e9;padding:clamp(12px,3vw,24px)}
header{display:flex;align-items:center;gap:8px;flex-wrap:wrap}button{padding:8px 14px;border:1px solid #bdd0d7;border-radius:8px;background:#fff;color:#213d51;font:inherit;cursor:pointer}button[aria-pressed=true]{background:#0d605b;color:white}
strong,b{font-variant-numeric:tabular-nums}section{display:flex;gap:5%;margin:20px 0 4px}section div{flex:1;color:#496273;font-size:clamp(13px,2vw,16px)}b{display:block;color:#0a625b;font-size:32px}
svg{width:100%;display:block;touch-action:pan-y;cursor:crosshair}input{width:100%;accent-color:#106b62;cursor:pointer}#note{background:#edf7f3;border-left:4px solid #116a5e;padding:12px}footer{font-size:14px;color:#495e6e}
</style>
<main><small>路线 A　 /　四个开发路口　 /　已知参考的理论结果</small>
<h1>切开运动约束后，还会有多少次超限？</h1>
<p>切一处，表示允许两侧轨迹各自运动。所有原配对都保留。拖动滑块或点击图中位置，查看理论上仍必须超过距离阈值的最少帧次。</p>
<article><header><strong>误差阈值　</strong><button id="ten">10 米</button><button id="twenty">20 米</button></header>
<section aria-live="polite"><div>最多切开（处）<b id="budget"></b></div><div>最少超限（次）<b id="bad"></b></div><div>比不切时少（次）<b id="diff"></b></div></section>
<svg viewBox="0 0 660 275" role="img" aria-label="横轴为最多切口数，纵轴为最少超限帧次"></svg>
<input type="range" min="0" max="75" value="20" aria-label="最多切口数">
<p id="note"></p></article>
<footer>四路口合计 58,946 次配对。原时刻速度上限 30 米/秒，相邻平均速度之差折算的加速度上限 8 米/秒²。两档阈值分别求最优。曲线使用参考答案，可用于检查模型限制，不能作为实际定位成绩或人工节省量。原算法 K 仍有 302 次超过 10 米，99 次超过 20 米。</footer></main>
<script>
const data=DATASET, $=s=>document.querySelector(s), slider=$('input'), chart=$('svg');
let t=10;
function draw(){
const f=data[t],n=f.length-1,k=+slider.value,x=i=>46+585*i/n,y=a=>228-196*a/f[0];
$('#budget').textContent=k;$('#bad').textContent=f[k];$('#diff').textContent=f[0]-f[k];
let j=f.findIndex((v,i)=>i>k&&v<f[k]);
$('#note').textContent=j<0?'已经可以全部达标。仍需事后知道参考位置，才能构造这样的方案。':'要再减少超限次数，至少还需增加 '+(j-k)+' 处切口。届时最少超限 '+f[j]+' 次。';
let g='';function label(a,b,s,c='#405a6c',anchor='middle'){g+='<text x="'+a+'" y="'+b+'" fill="'+c+'" font-size="16" text-anchor="'+anchor+'">'+s+'</text>'}
for(let v of t==10?[0,15,30,45,59]:[0,3,6,9,11]){
g+='<path d="M46 '+y(v)+'H631" stroke="#deeaeb"/>';label(34,y(v)+5,v,'#405a6c','end')}
for(let v of t==10?[0,15,30,45,60,75]:[0,3,6,9,13])label(x(v),254,v);
g+='<path fill="none" stroke="#0b7567" stroke-width="3" d="M46 32'+f.slice(1).map((v,i)=>'H'+x(i+1)+'V'+y(v)).join('')+'"/>';
g+='<path stroke="#b25425" stroke-dasharray="4 4" d="M'+x(k)+' 228V'+y(f[k])+'"/><circle fill="#ba5024" stroke="white" stroke-width="2" cx="'+x(k)+'" cy="'+y(f[k])+'" r="7"/>';
label(x(k)+(k>n*.77?-10:10),y(f[k])-12,k+' 处 · '+f[k]+' 次','#a53b14',k>n*.77?'end':'start');
chart.innerHTML=g;
}
function change(u){t=u;slider.max=data[t].length-1;slider.value=t==10?20:5;$('#ten').setAttribute('aria-pressed',t==10);$('#twenty').setAttribute('aria-pressed',t==20);draw()}
slider.oninput=draw;$('#ten').onclick=()=>change(10);$('#twenty').onclick=()=>change(20);
chart.onclick=e=>{let r=chart.getBoundingClientRect();slider.value=Math.round(((e.clientX-r.left)*660/r.width-46)/585*slider.max);draw()};change(10)
</script></html>
""".replace(
        "DATASET", json.dumps(data)
    )


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else P / "index.html"
    if target.exists():
        assert target.read_text(encoding="utf8") == render()
    else:
        target.write_text(render(), encoding="utf8", newline="")
