// Local render. Supply the output folder and playwright-core module path.
const {chromium}=require(process.argv[3] || 'playwright-core');
const path=require('node:path'), fs=require('node:fs'), {pathToFileURL}=require('node:url');
(async()=>{
const dest=path.resolve(process.argv[2]), folder=path.join(dest,'clip');
if(dest.startsWith(path.resolve(__dirname,'../..')+path.sep))throw Error('Use a private folder outside git');
fs.mkdirSync(folder,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
try{
const page=await browser.newPage({viewport:{width:1440,height:810}});
await page.goto(pathToFileURL(path.join(dest,'index.html')).href+'#track');
await page.addStyleTag({content:'header,.tools,#examples,footer,#viewer .box .row:last-of-type button,#viewer .box .row:last-of-type input,#viewer .box .row:last-of-type select,#detail{display:none!important}main{padding:0 16px;max-width:none}#viewer .twocol{margin:8px 0}#viewer .box{padding:10px 16px}#graph{height:155px}.legend{margin:7px 0}'});
const marks=await page.evaluate(()=>{
const a=document.createElement("div");
a.className="row";
a.style.cssText="padding:14px 4px 0";
a.innerHTML='<h2>固定路口 13　·　远端改善示例</h2><span>原相机与世界坐标对照　 /　R 二阶段融合　 /　K 融合与运动优化</span><small>开发样本　·　按表现选取</small>';
document.querySelector('main').prepend(a);
return data.map(v=>v[1]-data[0][1])});
for(let i=0;i<marks.length;i++){
await page.evaluate(async i=>{render(i);await document.getElementById('picture').decode()},i);
await page.screenshot({path:path.join(folder,'frame'+String(i).padStart(4,'0')+'.jpg'),type:'jpeg',quality:93});
}
fs.writeFileSync(path.join(folder,'times.json'),JSON.stringify(marks));
console.log(marks.length,marks.at(-1));
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
