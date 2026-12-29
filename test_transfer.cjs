// Isolated desktop archive. Real LAN transfers are opt-in and target our dedicated AVD only.
const {chromium}=require('playwright')
const {spawn,execFileSync}=require('node:child_process')
const {mkdtempSync,readFileSync}=require('node:fs')
const {tmpdir}=require('node:os')
const {join}=require('node:path')
const {createHash}=require('node:crypto')
const assert=require('node:assert/strict')
const delay=ms=>new Promise(r=>setTimeout(r,ms))
const ip=process.env.MEMORY4K_TEST_IP
const avd=process.env.MEMORY4K_ANDROID_UI==='yes'
const apk='Memory4K-2.0.0.apk'
const emulator=(...args)=>execFileSync(join(__dirname,'mobile/tools/platform-tools/adb.exe'),
 ['-P','5049','-s','emulator-5574',...args],{windowsHide:true,timeout:30000,encoding:'utf8'})
const shell=(...args)=>emulator('shell',...args)
async function elements(){
 let xml
 for(let n=0;n<4;n++){
   try{
     const file='/sdcard/phoneUi-'+Date.now()+'.xml'
     shell('uiautomator','dump',file)
     xml=shell('cat',file)
     if(xml.includes('<hierarchy')&&xml.includes('</hierarchy>'))break
   }catch(e){if(n===3)throw e}
   await delay(800)
 }
 if(!xml?.includes('</hierarchy>'))throw Error('no fresh UI dump')
 return [...xml.matchAll(/<node [^>]*?text="([^"]*)"[^>]*?content-desc="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"/g)]
   .map(([,text,desc,x1,y1,x2,y2])=>({text:text||desc,x:Math.floor((+x1+ +x2)/2),y:Math.floor((+y1+ +y2)/2)})).filter(v=>v.text)
}
async function findPhone(label,click=true,attempts=3){
 let list
 for(let n=0;n<attempts;n++){
   await delay(380)
   list=await elements()
   const found=list.find(v=>v.text===label)||(label.endsWith('.png')&&list.find(v=>v.text.includes(label)&&!v.text.startsWith('Preview the file')))
   if(found){
     if(click)shell('input','tap',String(found.x),String(found.y))
     return
   }
 }
 throw Error('Missing '+label+' in isolated device UI. Visible labels: '+list.map(v=>v.text.slice(0,25)).filter(t=>!t.includes('|')).join(','))
}
async function scan(page,tmp,mode){
 const name='m4k'+Date.now()+'.png'
 const file=join(tmp,name)
 const remote='/sdcard/Download/'+name
 await page.locator('#pairQr').screenshot({path:file})
 emulator('push',file,remote)
 shell('am','broadcast','-a','android.intent.action.MEDIA_SCANNER_SCAN_FILE','-d','file://'+remote)
 await findPhone('局域网直传')
 await findPhone('选择二维码图片')
 await findPhone(name)
 await findPhone(mode==='receive'?'确认发送':'确认接收')
 console.log('Phone confirmed',mode)
}
;(async()=>{
 const tmp=mkdtempSync(join(tmpdir(),'memory4k-pair-'))
 const proc=spawn('python',['-X','utf8','app.py','--port','0','--no-browser','--db',join(tmp,'test.db')],{windowsHide:true})
 let browser,p
 try{
  const url=await new Promise((resolve,reject)=>{proc.stdout.once('data',b=>resolve(b.toString().match(/http[^ ]+/)[0]));proc.once('exit',reject)})
  browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--no-proxy-server']})
  p=await browser.newPage({viewport:{width:1280,height:800}})
  const errors=[]
  p.on('pageerror',e=>errors.push(e.message))
  p.on('dialog',d=>d.accept())
  p.setDefaultTimeout(8500)
  const $=id=>p.locator('#'+id)
  const click=id=>$(id).click()
  const wait=(id,str)=>p.waitForFunction(([id,str])=>document.getElementById(id)?.textContent.includes(str),[id,str])
  await p.goto(url)
  await wait('limit','4096')
  await p.waitForFunction(()=>document.getElementById('skipLocal')||/CPU|GPU/.test(document.getElementById('localModel')?.textContent))
  if(await $('skipLocal').isVisible())await click('skipLocal')
  await click('fork')
  await $('origin').selectOption('new')
  await $('name').fill('独立实验')
  await $('p').fill('我叫弦。我用第一人称与对方交流。')
  await click('create')
  await wait('branch','独立实验')
  await click('mode');await wait('mode','人工')
  const memo='我记得小满喜欢茉莉花茶。\n我们约好一起看流星。🌙'
  await click('edit');await $('draft').fill(memo);await $('reason').fill('不允许跨端传输此条理由');await click('apply')
  await wait('memory','流星')
  await click('fork')
  await click('memoryOut')
  const download=p.waitForEvent('download')
  await click('confirmMemoryOut')
  const file=await download
  const raw=readFileSync(await file.path(),'utf8')
  assert.deepEqual(JSON.parse(raw),{format:'memory4k-1',cap:4096,memory:memo,persona:'我叫弦。我用第一人称与对方交流。'})
  await click('fork')
  const chooser=p.waitForEvent('filechooser')
  await click('memoryIn')
  await (await chooser).setFiles(await file.path())
  await $('portableName').fill('文件传入')
  await click('confirmMemoryIn')
  await wait('branch','文件传入')
  assert.equal(await $('memory').textContent(),memo)
  assert.equal(await $('branch').inputValue(),'3')
  console.log('PASS browser: portable file preview, whitelist, independent branch')
  if(!ip){
    const fixture=join(__dirname,'实验记录','一册版画.m4k.txt')
    const item=JSON.parse(readFileSync(fixture,'utf8'))
    assert.equal(Buffer.byteLength(item.memory),4096)
    await click('fork')
    const picker=p.waitForEvent('filechooser')
    await click('memoryIn')
    await (await picker).setFiles(fixture)
    await wait('content','4096 / 4096 B')
    await $('portableName').fill('一册版画')
    await click('confirmMemoryIn')
    await wait('branch','一册版画')
    assert.equal(await $('memory').textContent(),item.memory)
    await click('fork')
    await click('memoryOut')
    const exported=p.waitForEvent('download')
    await click('confirmMemoryOut')
    assert.deepEqual(JSON.parse(readFileSync(await (await exported).path(),'utf8')),item)
    await $('branch').selectOption('3')
    await wait('memory','流星')
    assert.equal(await $('memory').textContent(),memo)
    console.log('PASS shipped 4096-byte sample, import and round trip, original preserved')
  }
  if(ip){
    const open=async mode=>{
      await click('quickLan')
      await $('lanIp').selectOption(ip)
      await $('direction').selectOption(mode)
      await click('enableLan')
      await $('pairQr').waitFor()
    }
    await open('apk')
    const target=await $('pairCode').textContent()
    const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true})
    try{
      await page.goto(target)
      const d=page.waitForEvent('download')
      await page.locator('a').click()
      const downloaded=await d
      assert.equal(downloaded.suggestedFilename(),apk)
      const path=join(tmp,apk)
      await downloaded.saveAs(path)
      const actual=createHash('sha256').update(readFileSync(path)).digest('hex')
      assert.equal(actual,readFileSync(join('mobile/out',apk+'.sha256'),'ascii').trim())
      console.log('PASS browser: same-LAN APK digest and name')
      if(avd){
        assert.equal(shell('getprop','ro.kernel.qemu').trim(),'1')
        assert.match(emulator('install','--no-incremental','-r',path),/Success/)
        shell('am','start','-W','-n','cn.memory4k.lab/.Main')
        await findPhone('查看记忆',false,6)
        console.log('PASS Android: installed actual downloaded APK')
      }
    }catch(e){throw Error(e.message.replaceAll(target,'[temporary link]'))}
    await page.close()
    await wait('heading','安装包已发送')
    await click('close')
    if(avd){
      if(process.env.MEMORY4K_MODEL_UI==='yes'){
        await open('model');await scan(p,tmp,'model')
        await findPhone('取消导入')
        await findPhone('已取消导入，原模型未改变。',false)
        await findPhone('关闭');await click('close')
        await findPhone('API 配置')
        assert((await elements()).map(v=>v.text).join(' ').includes('离线模型已校验'))
        await findPhone('关闭')
        console.log('PASS phone cancellation is reversible and keeps existing model')
        await open('model');await scan(p,tmp,'model')
        await p.waitForFunction(()=>document.getElementById('heading').textContent==='传输完成',null,{timeout:540000})
        await findPhone('Ping',false,8)
        const state=(await elements()).map(v=>v.text).join(' ')
        assert(state.includes('已校验'))
        await findPhone('关闭');await click('close')
        console.log('PASS Android UI: received and installed the entire model, verified on phone')
      }
      await open('send');await scan(p,tmp,'send')
      await findPhone('创建独立分支')
      await findPhone('记忆内容',false)
      const labels=(await elements()).map(t=>t.text).join(' ')
      assert(labels.includes('局域网直传创建')&&labels.includes('小满喜欢茉莉花茶')&&labels.includes('看流星')&&!labels.includes('不允许跨端'))
      await wait('heading','传输完成')
      await click('close')
      console.log('PASS Android UI: real desktop QR image, file picker, preview, memory import')
      await open('receive');await scan(p,tmp,'receive')
      await findPhone('发送完成',false)
      await wait('heading','确认导入记忆')
      assert.equal(await $('branch').inputValue(),'3')
      await $('portableName').fill('从手机传回')
      await click('confirmMemoryIn')
      await wait('branch','从手机传回')
      assert.equal(await $('branch').inputValue(),'4')
      await wait('last','局域网直传创建')
      assert.equal(await $('memory').textContent(),memo)
      await $('branch').selectOption('2')
      await wait('last','不允许跨端')
      assert.equal(await $('memory').textContent(),memo)
      console.log('PASS both UIs: Android to desktop, original archive retained')
    }
    await open('send')
    const stopped=p.waitForResponse(r=>r.url()===url+'api/lanClose')
    await click('cancelLan')
    assert((await stopped).ok())
    console.log('PASS explicit cancellation')
  }
  assert.deepEqual(errors,[])
 }finally{
  if(p)await p.evaluate(()=>fetch('/api/quit',{method:'POST',headers:{'Content-Type':'application/json','X-Session':document.querySelector('meta[name=session]').content},body:'{}'})).catch(()=>{})
  if(browser)await browser.close()
  if(proc.exitCode===null){await Promise.race([new Promise(r=>proc.once('exit',r)),delay(2500)]);if(proc.exitCode===null)proc.kill()}
 }
})().catch(e=>{console.error(e);process.exitCode=1})
