// Optional local UI smoke test. Run only against the authorized private package.
"use strict";

const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH || undefined});
 try{
 const p=await browser.newPage({viewport:{width:1366,height:768}});
 let errors=[],external=[];
 p.on('pageerror',e=>errors.push(String(e)));p.on('request',r=>{if(!r.url().startsWith('file:'))external.push(r.url().split(':')[0])});
 p.on('console',e=>{if(e.type()==='error')errors.push('console error')});
 await p.goto(pathToFileURL(path.join(__dirname,"blind25.html")).href);
 assert.ok(await p.isDisabled('#start'));assert.ok(await p.isVisible('#error'));
 await p.goto(pathToFileURL(path.resolve(process.env.NODE25B_PACK,"review/index.html")).href);
 assert.ok(await p.isEnabled('#start'));assert.ok(await p.isHidden('#desk'));assert.ok(await p.isHidden('#download'));
 // Enter only the rendering function in a temporary, empty browser profile.
 // No eligibility click, responses, completed records, downloads or screenshots.
 await p.evaluate(()=>loadCase());
 assert.ok(await p.evaluate(()=>ready && $("error").hidden));
 assert.ok(await p.isVisible('#desk'));
 await p.click('#play');await p.waitForTimeout(380);await p.click('#back');await p.click('#mark');
 await p.click('#scene');assert.ok(await p.isVisible('#big'));await p.click('#nextZoom');await p.click('#closeZoom');
 await p.click('#pause');assert.ok(await p.isVisible('#gate'));assert.ok(await p.isHidden('#desk'));
 await p.reload();assert.ok(await p.evaluate(()=>!!state.draft&&!state.rows.length&&!state.draft.target));
 await p.evaluate(()=>loadCase());
 await p.evaluate(()=>window.dispatchEvent(new Event("blur")));
 assert.ok(await p.isHidden('#desk'));
 const metrics=await p.evaluate(async()=>{
   const cases=pack.items.slice();
   const results={groups:0,candidates:0,middle:0,frames:0,views:0,blank:true};
   for(const t of cases){
     // Change the first preview in memory. Never advance through the submit action.
     hide();pack.items[0]=t;state.draft=null;await loadCase();
     if(!ready)throw Error("not ready");
     results.frames+=images.length;results.groups++;
     for(let i=0;i<t.options.length;i++){
       selectCase(i);results.candidates++;results.middle+=Object.keys(between(i)).length;
       for(let f=startFrame(i);f<images.length;f++){paint(f);results.views++}
       if(!allViewed(i)||!$('finish').disabled||!$('download').hidden||!$('decision').disabled)throw Error('unexpected control state');
       if(draft.target!==null||draft.labels.some(Boolean)||draft.middle.some(Boolean)||draft.decision!==null||state.rows.length)throw Error('nonempty');
     }
   }
   return results;
 });
 console.log(metrics,{errors:errors.length,external:external.length});
 assert.equal(metrics.views,2165);assert.equal(metrics.frames,1111);assert.equal(metrics.groups,36);assert.equal(metrics.candidates,92);assert.equal(metrics.middle,373);assert.ok(!errors.length&&!external.length);


 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
