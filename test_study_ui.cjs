// Real HTTP handler, SQLite and UI. Deterministic responses make the UI assertions reproducible.
const {chromium}=require('playwright')
const {spawn}=require('node:child_process')
const {mkdirSync,mkdtempSync}=require('node:fs')
const {tmpdir}=require('node:os')
const {join}=require('node:path')
const assert=require('node:assert/strict')
const proc=spawn('python',['-X','utf8','-u','-c',[
 'import app,experiment,research,sys,time',
 'stop_demo=True',
 'from test_lab import decision',
 'def ask(slot,system,user,*args):',
 '    global stop_demo',
 '    if stop_demo and user==research.QUESTIONS[1]:stop_demo=False;time.sleep(1.7)',
 '    if user in research.STEPS:',
 '        n=research.STEPS.index(user)',
 '        return decision("rewrite",["寒枫关心 AI 消失时的伦理问题，重视告别。","寒枫重视告别。","告别很重要。"][n],"留住重点，去掉场景。")',
 '    if research.RELEASE in system:return decision("rewrite","对方喜欢雨后的松香。")',
 '    if user in research.TRANSFER:return "情境选择"',
 '    if user in research.QUESTIONS:return ("我还记得那次讨论。" if "临终" in system else "我不记得细节了。")',
 '    if user.startswith("这是你"):return decision("keep","","只在这一轮重读。","我现在看到旧文字了。")',
 '    return decision("add","对方爱好写信。","稳定偏好","好，我们一起写信。")',
 'experiment.call=ask',
 'with app.serve(sys.argv[1]) as server:',
 '    print("http://"+server.host+"/")',
 '    server.serve_forever()'
].join('\n'),join(mkdtempSync(join(tmpdir(),'memory4k-research-')),'study.db')],{windowsHide:true})
proc.stderr.on('data',chunk=>console.error(chunk.toString()))
const out=join(__dirname,'installer','build','views')
mkdirSync(out,{recursive:true})
;(async()=>{
 const url=await new Promise((res,rej)=>{proc.stdout.once('data',b=>res(b.toString().trim()));proc.once('exit',rej)})
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
 let page
 try{
  const errors=[]
  page=await browser.newPage({viewport:{width:1366,height:860}})
  page.setDefaultTimeout(5000)
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)})
  page.on('dialog',d=>d.accept())
  const shot=name=>page.screenshot({path:join(out,name+'.png'),fullPage:true})
  const click=id=>page.click('#'+id)
  const jump=k=>page.click('button[data-area='+k+']')
  const wait=(id,str)=>page.waitForFunction(([i,s])=>document.getElementById(i)?.textContent.includes(s),[id,str])
  async function widths(name){
   for(const [width,height] of [[320,640],[390,844],[744,500],[820,920],[980,700],[1366,860]]){
    await page.setViewportSize({width,height})
    const problems=await page.evaluate(()=>[...document.querySelectorAll('header,body,#bar,#studyBody,.rGrid,.card,.forkItem,.studyNav,.sheet,.rSection,.rTitle,dialog,.rDetail')].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+3).map(e=>[e.id||e.className,e.scrollWidth-e.clientWidth]))
    if(problems.length)errors.push([name,width,problems])
    if(width===390||width===1366)await shot(name+width)
   }
  }
  await page.goto(url)
  await wait('limit','4096')
  await page.waitForFunction(()=>document.getElementById('skipLocal')||/CPU|GPU/.test(document.getElementById('localModel')?.textContent))
  if(await page.isVisible('#skipLocal'))await click('skipLocal')
  await widths('home')
  await click('study')
  await click('trySample')
  await page.selectOption('#sampleType','six')
  await click('loadSample')
  await page.waitForSelector('[data-note="0"]')
  assert.equal(await page.locator('.slice').count(),6)
  await widths('notes')
  await click('retag')
  await page.selectOption('#chooseType','3')
  await click('confirmKind')
  await wait('noteList','习惯')
  await click('checkNow')
  await click('observeNow')
  await wait('completed','1 / 5')
  await click('stopStudy')
  await wait('notice','已停止')
  assert.equal(await page.locator('#viewRight').count(),0)
  await click('observeNow')
  await wait('beforeAfter','还记得')
  await jump('notes')
  for(let i=0;i<3;i++){
   await click('abstractOne')
   await page.waitForFunction(n=>document.querySelectorAll('.rStep').length===n,i+2)
  }
  await widths('chain')
  await click('checkNow');await click('observeNow')
  await wait('beforeAfter','5 / 5')
  await page.locator('[data-mark="2-0"]').click()
  await page.locator('.checkGrid input').first().check()
  await page.fill('#fieldNote','不曾记得')
  await click('saveNote')
  await wait('beforeAfter','不曾记得')
  await widths('test')
  await page.click('[data-suite="transfer"]')
  await wait('observeNow','运行三问')
  await click('observeNow');await wait('beforeAfter','情境选择')
  assert.equal(await page.locator('#beforeAfter .rAnswer').count(),3)
  await page.click('[data-suite="five"]')
  await wait('beforeAfter','不曾记得')
  await widths('suite')
  await jump('archive')
  assert.equal(await page.locator('.lost').count(),3)
  await page.fill('#lostSearch','赛博临终')
  assert.equal(await page.locator('.lost').count(),1)
  await widths('archive')
  await page.click('[data-return]')
  assert(!(await page.inputValue('#backText')).includes('留住重点'))
  await click('returnNow')
  await wait('messages','看到旧文字')
  assert(!(await page.textContent('#memory')).includes('临终'))
  await click('studyShortcut')
  await click('cadence')
  await page.fill('#autoCheck','2')
  await click('saveCadence')
  await jump('forks')
  await click('openGroup')
  await click('makeGroup')
  await wait('studyBody','已对齐')
  await click('groupSay')
  await page.selectOption('#storyMode','different')
  for(let i=0;i<5;i++)await page.fill('#story'+i,'我喜欢写信。'+i)
  await click('runGroup')
  await wait('studyBody','各 1 轮')
  await click('groupForget');await click('runGroup')
  await wait('studyBody','自主遗忘')
  await click('groupCheck');await click('runGroup')
  await wait('matrix','五路回答')
  await page.click('[data-topic="3"]')
  await widths('forks')
  await click('groupCheck');await page.selectOption('#groupSuite','transfer');await click('runGroup')
  await wait('matrix','一天的选择')
  assert.equal(await page.locator('#matrix [data-topic]').count(),3)
  await page.click('[data-topic="1"]')
  await wait('matrix','工程师')
  const event=page.waitForEvent('download')
  await click('exportBatch')
  assert((await event).suggestedFilename().includes('五路'))
  await page.evaluate(()=>localStorage.clear());await page.reload();await wait('limit','4096')
  await click('study');await jump('forks')
  await wait('matrix','五路回答')
  await page.locator('[data-join]').first().click()
  await click('fork')
  await click('splitLink')
  await page.waitForSelector('#makeGroup')
  console.log('Issues',JSON.stringify(errors))
  assert.deepEqual(errors,[])
  console.log('PASS all four V2 panels, six viewports each, archive return, annotations, five forks, restart and export')
 }catch(e){
  if(page){
   console.log(await page.locator('#notice,#feedback').allTextContents())
   await page.screenshot({path:join(out,'failure.png')})
  }
  throw e
 }finally{
  if(page)await page.evaluate(()=>api('quit')).catch(()=>{})
  await browser.close()
  if(proc.exitCode==null)proc.kill()
 }
})().catch(e=>{console.error(e);proc.kill();process.exitCode=1})
