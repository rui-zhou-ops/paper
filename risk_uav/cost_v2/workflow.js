const store='uavdt-anchor-20261222-d2-v1';
let index=0,data={},start=0,took=0,ready=false,serial=0,cases=[],state={};
try{data=JSON.parse(localStorage.getItem(store)||'{}')}catch(e){}
function refresh(){
 cases=[];state={};
 function split(g){
  if(g.length<2)return;
  const j=g.reduce((best,x,i)=>x.score<g[best].score?i:best,0);
  const c=g[j],r=data[c.id];
  cases.push(c);
  state[c.id]=[r?'queried':'pending',''];
  if(!r){for(const item of g)if(item.id!==c.id)state[item.id]=['pending_chain',c.id];return}
  let l=j,h=j;
  if(r.answer==='same'){
   while(l>0&&j-l<3&&g[l-1].score>=.40)l--;
   while(h+1<g.length&&h-j<3&&g[h+1].score>=.40)h++;
   for(let k=l;k<=h;k++)if(k!==j)state[g[k].id]=['suggested',c.id];
  }
  split(g.slice(0,l));split(g.slice(h+1));
 }
 groups.forEach(split);
 if($('#extra').checked){
  const votes={};
  for(const c of cases){
   const v=votes[c.seq]??={count:0,ok:0,open:false};
   if(!data[c.id])v.open=true;
   else {v.count++; if(data[c.id].answer==='same')v.ok++}
  }
  for(const id of singles){
   const v=votes[ledger[id][0]];
   if(v&&!v.open&&v.count>=10&&v.ok/v.count>=.70)state[id]=['scene_suggested',''];
  }
 }
 const values=Object.values(state);
 const suggested=values.filter(x=>x[0]==='suggested').length;
 const extra=values.filter(x=>x[0]==='scene_suggested').length;
 const pending=values.filter(x=>x[0]==='pending_chain').length;
 $('#stats').textContent='总计 '+Object.keys(ledger).length+' 个事件　·　链内建议 '+suggested+'　·　独立建议 '+extra+'　·　等待锚点回答 '+pending+'　·　单独处理 '+(Object.keys(ledger).length-values.length);
}
refresh();

$('#extra').onchange=refresh;
