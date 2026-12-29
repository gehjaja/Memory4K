const {chromium}=require('playwright')
const {spawn}=require('node:child_process')
const {mkdtempSync,copyFileSync,existsSync,readdirSync}=require('node:fs')
const {tmpdir}=require('node:os')
const {join}=require('node:path')
const assert=require('node:assert/strict')
const tmp=mkdtempSync(join(tmpdir(),'memory4k-device-'))
const db=join(tmp,'test.db')
for(const n of readdirSync(__dirname))if(/\.(py|js|html|css|svg)$/.test(n))copyFileSync(join(__dirname,n),join(tmp,n))
async function test(browser,root,flow){
 const proc=spawn('python',['-X','utf8',join(root,'app.py'),'--port','0','--no-browser','--db',db],{windowsHide:true})
 let p
 try{
   const url=await new Promise((res,rej)=>{proc.stdout.once('data',b=>res(b.toString().match(/http[^ ]+/)[0]));proc.once('exit',rej)})
   p=await browser.newPage({viewport:{width:1280,height:800}})
   p.setDefaultTimeout(45000)
   p.on('dialog',d=>d.accept())
   await p.goto(url)
   await p.waitForFunction(()=>!!window.document.querySelector('#limit').textContent)
   await flow(p)
 }finally{
   if(p){await p.evaluate(()=>api('quit')).catch(()=>{});await p.close()}
   if(proc.exitCode===null)await Promise.race([new Promise(r=>proc.once('exit',r)),new Promise(r=>setTimeout(r,3000))])
   if(proc.exitCode===null)proc.kill()
 }
}
;(async()=>{
 const b=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'})
 try{
   await test(b,tmp,async p=>{
     await p.locator('#applyLocal').waitFor()
     assert(!existsSync(join(tmp,'runtime')))
     await p.click('#skipLocal');await p.click('#localModel');await p.click('#cloudOnly')
     await p.locator('#template').waitFor()
     assert(!existsSync(join(tmp,'runtime')))
     console.log('PASS clean startup and API skip without downloads')
   })
   if(!process.env.MEMORY4K_GPU_TEST)return
   await test(b,__dirname,async p=>{
     await p.click('#localModel');await p.check('#wantGpu');await p.click('#applyLocal')
     await p.waitForFunction(()=>document.querySelector('#content').textContent.includes('层'))
     console.log('GPU',await p.locator('#content .pre').textContent())
     await p.click('#close');await p.fill('#input','你好，我叫小满，最喜欢茉莉花茶，请记住。')
     const now=Date.now()
     await p.click('#send');await p.waitForFunction(()=>document.querySelector('#memory').textContent.includes('茉莉'))
     console.log('PASS GPU chat',Date.now()-now,'ms',await p.locator('#memory').textContent())
   })
   await test(b,__dirname,async p=>{
     await p.click('#localModel');assert(await p.isChecked('#wantGpu'))
     await p.uncheck('#wantGpu');await p.click('#applyLocal')
     await p.waitForFunction(()=>document.querySelector('#localModel').textContent.includes('CPU'))
     await p.click('#close');await p.click('#settings');await p.click('#ping')
     await p.waitForFunction(()=>document.querySelector('#feedback').textContent.includes('通过'))
     console.log('PASS GPU persistence, CPU switch and ping')
   })
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
