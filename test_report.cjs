const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const {join}=require('node:path')
;(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
 try{
  const p=await browser.newPage({viewport:{width:1280,height:880}})
  const problems=[]
  p.on('pageerror',e=>problems.push(e.message))
  p.on('request',r=>{if(!r.url().startsWith('file:'))problems.push('network')})
  await p.goto(pathToFileURL(join(__dirname,'实验记录/告别之后.html')).href)
  const buttons=p.locator('#stages button')
  assert.equal(await buttons.count(),5)
  assert.equal(await p.locator('#complete blockquote').count(),40)
  assert.equal(await p.locator('#cRaw blockquote').count(),30)
  const choices=p.locator('#cPair blockquote')
  assert((await choices.first().textContent()).includes('告别信'))
  assert((await choices.last().textContent()).includes('咖啡'))
  await p.locator('#cPick button').last().click()
  assert.equal(await choices.first().textContent(),await choices.last().textContent())
  await p.locator('#cPair select').first().selectOption({index:0})
  assert((await p.textContent('#cPair')).includes('赛博临终关怀'))
  assert((await p.locator('#pair blockquote').first().textContent()).includes('告别对话'))
  await buttons.first().click()
  assert((await p.locator('#pair blockquote').first().textContent()).includes('反馈'))
  await p.locator('#pick button').first().click()
  assert((await p.locator('#pair blockquote').first().textContent()).includes('寒枫'))
  for(const width of [1280,320,390,760]){
   await p.setViewportSize({width,height:900})
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   if(width===1280)await p.screenshot({path:'installer/build/report-preview.png'})
  }
  const raw=require('./实验记录/五路同行原始记录.json')
  const tap=async(id,index)=>p.locator('#'+id+' button').nth(index).click()
  await p.setViewportSize({width:1280,height:950})
  const side=pathToFileURL(join(__dirname,'实验记录/五路同行.html')).href
  await p.goto(side)
  assert.equal(await p.locator('#matrix blockquote').count(),5)
  assert.equal(await p.locator('#matrix details').count(),0)
  assert(!(await p.locator('#keys').isVisible()))
  await p.screenshot({path:'installer/build/parallel-preview.png'})
  await p.locator('#reveal').click()
  assert(await p.locator('#keys').isVisible())
  assert.equal(await p.locator('#matrix details').count(),5)
  for(let i=0;i<2;i++){
   await tap('mode',i)
   for(let j=0;j<5;j++){
    await tap('q',j)
    assert.deepEqual(await p.locator('#matrix blockquote').allTextContents(),
      raw.groups[i].records.map(r=>r.observation.answers[j]))
   }
  }
  await tap('mode',2)
  assert.deepEqual(await p.locator('#matrix .badge').allTextContents(),
   [5,0,0,0,0].map(n=>'原答相同 '+n+' / 5'))
  assert.equal(await p.locator('#matrix blockquote').count(),10)
  for(let i=0;i<5;i++){
   await tap('branches',i)
   for(let k=0;k<=6;k++){
    await tap('steps',k)
    const actual=await p.locator('#record .memory').evaluateAll(lists=>lists.map(
      el=>Array.from(el.children,x=>x.textContent).join('\n')))
    const events=raw.groups.map(g=>g.records[i].events[k-1])
    assert.deepEqual(actual,events.map(e=>k?e.after:raw.initial))
    if(k)assert.deepEqual(await p.locator('#record .reason').allTextContents(),events.map(e=>e.reason))
   }
  }
  await tap('branches',3)
  assert((await p.locator('#record .entry').last().textContent()).includes('决定保留'))
  await p.locator('#matrix summary').first().click()
  await p.locator('#record summary').first().click()
  for(const width of [1280,320,390,760]){
   await p.setViewportSize({width,height:900})
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   if(width===1280||width===390) await p.locator('#trace').screenshot({path:'installer/build/trace-'+width+'.png'})
  }
  await p.locator('#reveal').click()
  assert(!(await p.locator('#keys').isVisible()))
  assert.equal(await p.locator('#matrix details').count(),0)
  assert.deepEqual(problems,[])
  console.log('PASS offline reports in 4 widths, 40 + 30 + 50 answers, 60 transitions and both controls')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
