const {chromium}=require('playwright')
const {readFileSync,existsSync}=require('fs')
const {join}=require('path')
const assert=require('assert/strict')
const base=process.argv[2], mode=process.argv[3]
const port=readFileSync(join(base,'running.port'),'ascii')
;(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
 const p=await browser.newPage({viewport:{width:1280,height:800}})
 p.setDefaultTimeout(50000)
 p.on('pageerror',e=>console.error(e))
 p.on('dialog',d=>d.accept())
 try{
  await p.goto('http://127.0.0.1:'+port)
  await p.waitForFunction(()=>document.getElementById('limit')?.textContent.includes(' B'))
  if(mode==='installed'){
   await p.waitForFunction(()=>typeof S!=='undefined'&&S?.study&&!busy)
   // Initial model status resolves independently of the branch state.
   await p.waitForFunction(()=>S.slots.find(s=>s.id===B.slot)?.provider!=='local'||
     document.getElementById('skipLocal')||/CPU|GPU/.test(document.getElementById('localModel')?.textContent))
   if(await p.isVisible('#skipLocal'))await p.click('#skipLocal')
   await p.click('#study')
   assert.equal(await p.locator('.studyNav button').count(),4)
   assert.equal(await p.locator('.slice').count(),6)
   await p.click('button[data-area=observe]')
   assert.equal(await p.locator('[data-suite]').count(),2)
   await p.click('button[data-area=forks]');await p.waitForSelector('#openGroup')
   await p.click('button[data-area=archive]');await p.waitForSelector('#lostSearch')
   console.log('PASS installed UI, six classes, two suites, forks, archive, '+await p.textContent('#localModel'))
   return
  }
  assert((await p.textContent('#limit')).includes('4096'))
  if(mode==='study'){
   assert((await p.textContent('#memory')).includes('桂花茶'))
   await p.click('#study')
   await p.click('#trySample');await p.click('#loadSample')
   await p.waitForSelector('#abstractOne');await p.click('#abstractOne')
   await p.waitForFunction(()=>document.querySelectorAll('#focusNote .rStep').length===2)
   await p.click('#checkNow');await p.click('[data-suite=transfer]');await p.click('#observeNow')
   await p.waitForFunction(()=>document.querySelectorAll('#beforeAfter .rAnswer').length===3,{},{timeout:130000})
   await p.click('[data-area=archive]');await p.waitForSelector('[data-return]')
   console.log('PASS installed independent sample, live abstraction, three transfer queries, archive')
   return
  }
  if(mode==='resume'){
   await p.waitForFunction(()=>typeof S!=='undefined'&&S?.study&&!busy)
   assert((await p.textContent('#memory')).includes('寒枫'))
   await p.click('#study');await p.click('[data-area=observe]');await p.click('[data-suite=transfer]')
   assert.equal(await p.locator('#beforeAfter .rAnswer').count(),3)
   await p.selectOption('#branch','1')
   await p.waitForFunction(()=>document.getElementById('memory').textContent.includes('桂花茶'))
   console.log('PASS resumed last active branch and observation from a new port, returned to 1.2.1 memory')
   return
  }
  if(mode==='release'){
   await p.waitForFunction(()=>document.querySelector('#localModel').textContent.includes('CPU'))
   await p.click('#localModel')
   await p.waitForSelector('#wantGpu')
   assert((await p.textContent('#content')).includes('便携版'))
   await p.click('#close');await p.click('#settings');await p.click('#ping')
   await p.waitForFunction(()=>document.querySelector('#feedback').textContent.includes('通过'))
   console.log('PASS installed edition: CPU, model reference, Ping')
  }else if(mode==='fresh'){
   await p.waitForSelector('#skipLocal')
   await p.click('#skipLocal')
   assert(!existsSync(join(base,'runtime')))
   await p.click('#mode')
   await p.waitForFunction(()=>document.querySelector('#mode').textContent.includes('人工'))
   await p.click('#edit');await p.fill('#draft','安装验证 · 桂花茶');await p.fill('#reason','升级测试');await p.click('#apply')
   await p.waitForFunction(()=>document.getElementById('memory').textContent.includes('桂花茶'))
   console.log('PASS fresh without models, write memory')
  }else{
   assert((await p.textContent('#memory')).includes('桂花茶'))
   await p.click('#localModel')
   await p.waitForSelector('#wantGpu')
   assert((await p.textContent('#content')).includes('便携版'))
   if(mode==='upgrade'){
    await p.check('#wantGpu');await p.click('#applyLocal')
    await p.waitForFunction(()=>document.querySelector('#content').textContent.includes('层'))
    console.log('PASS actual GPU',await p.textContent('#content .pre'))
   }else assert(await p.isChecked('#wantGpu'))
   await p.click('#close')
   await p.click('#settings');await p.click('#ping')
   await p.waitForFunction(()=>document.querySelector('#feedback').textContent.includes('通过'))
   console.log('PASS upgrade memory and actual Ping')
  }
 } finally {
  await p.evaluate(()=>api('quit')).catch(()=>{})
  await browser.close()
 }
})().catch(e=>{console.error(e);process.exitCode=1})
