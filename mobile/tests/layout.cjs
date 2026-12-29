// Static Android asset layout checks in Chrome. The Phone bridge is a local fixture.
const {chromium}=require('playwright')
const {join}=require('node:path')
const {readFileSync,mkdirSync}=require('node:fs')
const {execFileSync}=require('node:child_process')
const assert=require('node:assert/strict')
const root=join(__dirname,'..')
const assets=join(root,'build','layout-assets')
const out=join(root,'build','layout')
const sizes=[[320,568],[360,640],[390,844],[412,860],[600,900],[744,360],[844,390],[980,690]]
;(async()=>{
 mkdirSync(out,{recursive:true})
 execFileSync('python',['-X','utf8','prepare.py'],{cwd:root,env:{...process.env,MEMORY4K_ASSETS:assets}})
 const rules=JSON.parse(readFileSync(join(assets,'rules.json'),'utf8'))
 const errors=[],fail=[]
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,hasTouch:true,isMobile:true})
  page.setDefaultTimeout(3500)
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/*',async route=>{
    const u=new URL(route.request().url())
    if(u.hostname!=='offline.memory4k.invalid')return route.abort()
    return route.fulfill({path:join(assets,u.pathname.slice(1))})
  })
  await page.addInitScript(r=>{
    const branch={name:'一段很长的分支名称'.repeat(3),id:1,slot:1,cap:4096,memory:'',dates:'[]',ttl:0,persona:r.persona,manual:1,rev:0}
    const slots=Object.values(r.templates).map((t,i)=>({...t,id:i+1}))
    window.Phone={send(id,op,payload){
       if(op==='download'){
         if(JSON.parse(payload).confirm!==true)throw Error('missing download consent')
         window.downloads=(window.downloads||0)+1
         window.phoneResult(id,btoa(JSON.stringify('Cancelled')),true)
         return
       }
       if(op!=='state')throw Error('Unexpected action '+op)
       const data={...r.study,groups:[],family:[],observations:[],study:{tags:[],groupId:0,policy:3,turns:0,auto:0,interval:0},branch,ready:false,used:0,branches:[branch,{...branch,id:2}],slots,templates:r.templates,events:[],reviews:[],shots:[],probes:r.probes}
       setTimeout(()=>window.phoneResult(id,btoa(unescape(encodeURIComponent(JSON.stringify(data)))),false),5)
    }}
  },rules)
  await page.goto('https://offline.memory4k.invalid/index.html')
  await page.waitForFunction(()=>document.querySelector('#limit')?.textContent.includes('4096'))
  assert.equal(await page.evaluate(()=>window.downloads||0),0)
  await page.click('#getModel')
  await page.locator('#modelLan').waitFor()
  await page.locator('#selectFile').waitFor()
  await page.screenshot({path:join(out,'download.png')})
  page.once('dialog',d=>d.dismiss())
  await page.click('#directDownload')
  assert.equal(await page.evaluate(()=>window.downloads||0),0)
  page.once('dialog',d=>d.accept())
  await page.click('#directDownload')
  assert.equal(await page.evaluate(()=>window.downloads),1)
  await page.click('#close')
  await page.click('#getApi')
  await page.locator('#template').waitFor()
  await page.click('#close')
  console.log('PASS Android consent, download bridge, file, LAN and API options')
  let count=0
  const documentPreview=(width,height)=>width===744||width===320
  for(const [width,height] of sizes){
    await page.setViewportSize({width,height})
    const check=async(label,ids)=>{
      count++
      const result=await page.evaluate(ids=>{
        const issues=[]
        if(ids.includes('memView')&&document.getElementById('memoryPanel').clientHeight<20)issues.push('no room for memory')
        if(ids.includes('stream')){
          const stream=document.getElementById('stream').getBoundingClientRect()
          if(stream.height<45)issues.push('no room for chat')
          if(['getModel','getApi'].some(k=>document.getElementById(k).getBoundingClientRect().bottom>stream.bottom+1))issues.push('partly hidden onboarding')
        }
        if(document.documentElement.scrollWidth>window.innerWidth+1)issues.push('root-x')
        for(const id of ids){
          const el=document.getElementById(id)
          if(!el||!el.getClientRects().length){issues.push(id+' hidden');continue}
          const r=el.getBoundingClientRect()
          if(r.width<2||r.height<2||r.left< -1||r.right>innerWidth+1)issues.push(id+' x:'+Math.round(r.left)+'..'+Math.round(r.right))
          if(!el.closest('dialog')&&!el.closest('#memView')&&(r.bottom>innerHeight+1||r.top< -1))issues.push(id+' y')
          if((id==='dialog'||id==='probes'||id==='research'||id==='timeline')&&el.scrollWidth>el.clientWidth+3)issues.push(id+' overflow '+(el.scrollWidth-el.clientWidth))
        }
        return issues
      },ids)
      if(result.length){
        fail.push([width,height,label,result])
        await page.screenshot({path:join(out,width+'-'+label+'.png')})
      }
    }
    await page.evaluate(()=>phonePage('home'))
    await check('home',['quickLan','settings','help','home','memNav','history','lab','branch','slot','fork','stream','input','send'])
    if(documentPreview(width,height))await page.screenshot({path:join(out,width+'-home-preview.png')})
    for(const key of ['memNav','history','lab']){
      await page.evaluate(k=>phonePage(k),key)
      await check(key,key==='memNav'?['memView','mode','memo','audit','aging','edit','export']:key==='lab'?['probes','pair','capture']:['timeline','filter','search'])
    }
    for(const tab of ['notes','archive','observe','forks']){
      await page.evaluate(t=>document.querySelector('button[data-area="'+t+'"]').click(),tab)
      await check('study-'+tab,['study','research'])
      if(tab==='observe'){
        await page.click('[data-suite="transfer"]')
        await check('transfer',['study','research'])
        await page.click('[data-suite="five"]')
      }
    }
    await page.evaluate(()=>phonePage('home'))
    for(const [name,controls] of Object.entries({quickLan:['lanPhoto','lanScan'],settings:['save','which','template','fill'],fork:['origin','name','memoryOut','memoryIn','lan','create'],help:['license','setup']})){
      await page.evaluate(k=>document.getElementById(k).click(),name)
      await check(name,['dialog','close',...controls])
      await page.evaluate(()=>document.getElementById('dialog').close())
    }
    await page.evaluate(()=>{phonePage('home');document.getElementById('input').focus()})
    await page.setViewportSize({width,height:Math.max(245,Math.round(height*.53))})
    await check('keyboard',['input','send'])
    if(documentPreview(width,height))await page.screenshot({path:join(out,width+'-keyboard.png')})
    await page.evaluate(()=>document.getElementById('input').blur())
  }
  console.log('Checks:',count,'JS errors:',errors,'layout issues:',JSON.stringify(fail))
  assert.equal(errors.length,0)
  assert.equal(fail.length,0)
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
