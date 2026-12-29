'use strict'
const pendingCalls=new Map()
let requestId=0,currentPage='home'
function phoneCall(op,data){
  return new Promise((resolve,reject)=>{
    const id=++requestId
    pendingCalls.set(id,{resolve,reject})
    Phone.send(id,op,JSON.stringify(data))
  })
}
window.phoneResult=(id,raw,failed)=>{
  const pair=pendingCalls.get(id)
  if(!pair)return
  pendingCalls.delete(id)
  try{
    const data=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(raw),c=>c.charCodeAt(0))))
    if(failed)pair.reject(Error(data))
    else pair.resolve(data)
  }catch(e){pair.reject(e)}
}
window.phoneProgress=p=>{
  if(!$('importPercent')){
    notify('正在接收并校验模型',false,true)
    $('feedback').innerHTML='<div class="row"><span id="importPercent"></span><span class="spacer"></span><button class="outline" id="stopImport">取消导入</button></div>'
    $('stopImport').onclick=()=>{
      Phone.cancelModelImport()
      $('stopImport').disabled=true
      $('importPercent').textContent='正在取消并清理临时文件…'
    }
  }
  if(!$('stopImport').disabled)$('importPercent').textContent='正在接收并校验模型 · '+p+'%'
}
function exportText(name,text){
  run(async()=>{await phoneCall('export',{name,text:'\ufeff'+text});notify('报告已保存')},'请选择保存位置…')
}
function phonePage(key){
  currentPage=key
  document.body.dataset.page=key
  for(const tab of ['home','history','lab','memNav','study'])$(tab).classList.toggle('selected',tab===key)
  $('workspace').hidden=!['home','memNav'].includes(key)
  document.querySelector('.chat').hidden=key!=='home'
  $('memView').hidden=key!=='memNav'
  $('timeline').hidden=key!=='history'
  $('probes').hidden=key!=='lab'
  $('research').hidden=key!=='study'
  if(key==='home')$('stream').scrollTop=$('messages').children.length?$('stream').scrollHeight:0
  if(key==='memNav')$('memoryPanel').scrollTop=0
  window.scrollTo(0,0)
}
function phoneState(){
  const local=S.slots.find(x=>x.id===B.slot).provider==='local'
  const setup=local&&!S.ready
  $('onboarding').hidden=!setup
  $('welcome').hidden=!setup&&S.events.some(e=>e.input)
  document.querySelector('.suggest').hidden=setup
  document.querySelector('#welcome p').textContent=setup?'选择离线模型或云端 API 开始对话。档案保存在这台手机上。':'和我聊聊吧。每次对话后，我都会决定哪些值得留下。'
  $('miniText').textContent='记忆  '+S.used+' / '+B.cap+' B'
  $('miniBar').style.width=100*S.used/B.cap+'%'
  $('input').placeholder=setup?'先连接模型，再开始实验…':'说点什么…'
  $('send').innerHTML=setup?'连接模型':'发送'+icon('up')
  if(currentPage==='home')$('stream').scrollTop=setup||!S.events.some(e=>e.input)?0:$('stream').scrollHeight
}
$('send').addEventListener('click',e=>{
  if(!$('onboarding').hidden){e.preventDefault();settings(B.slot)}
})
$('memNav').onclick=$('mini').onclick=()=>phonePage('memNav')
$('getApi').onclick=()=>settings(S.slots.find(s=>s.provider!=='local')?.id||0)
$('getModel').onclick=()=>modelInfo()
function modelInfo(){
  modal('离线 Qwen 模型','<p>手机端使用与电脑端相同的 Qwen3-4B-Instruct-2507 Q4_K_M。安装包不含权重。可以从 Hugging Face 直接下载，或从同一 Wi-Fi 的电脑局域网直传，也可以把电脑项目 runtime 下的 qwen3.gguf 复制到手机后手动选择。</p><p>文件约 2.50 GB，导入时还需至少 2.6 GB 可用空间。建议在内存充足的 64 位设备上使用。全程在本机推理，无需保持电脑开机。</p><div class="row actions"><button class="primary" id="directDownload">直接下载 · 2.50 GB</button><button class="outline" id="modelLan">局域网直传</button><button class="outline" id="selectFile">选择 GGUF 文件</button></div>')
  $('modelLan').onclick=phoneLan
  $('directDownload').onclick=()=>{
    if(confirm('确认从 Hugging Face 下载约 2.50 GB？建议连接 Wi-Fi，保持应用在前台。取消或中断后需要重新下载。'))prepareModel(true)
  }
  $('selectFile').onclick=()=>prepareModel(false)
  function prepareModel(download){run(async()=>{
    await phoneCall(download?'download':'import',{confirm:download})
    await refresh()
    const local=S.slots.find(s=>s.provider==='local')
    settings(local?.id||0)
    notify('模型已通过校验。点击 Ping 测试加载。',false,true)
  },download?'正在连接下载源…':'请选择模型文件…')}
}
function phoneSettings(id){
  const s=S.slots.find(x=>x.id===id)
  if(s?.provider==='local'){
    const row=document.createElement('div')
    row.innerHTML=S.ready?'<p class="phoneNote">离线模型已校验 · 在本机推理</p>':'<button class="primary" id="importFromApi">下载或导入离线模型</button>'
    $('which').parentElement.after(row)
    if(!S.ready)$('importFromApi').onclick=modelInfo
  }
  if(id&&id!==B.slot){
    const button=document.createElement('button')
    button.className='primary useSlot';button.textContent='使用此槽位'
    button.id='useSlot'
    $('save').parentElement.after(button)
    button.onclick=()=>run(async()=>{
      if(['name','provider','base','model','timeout','retries'].some(k=>$(k).value!==String(s[k]))||$('key').value||$('clear').checked)throw Error('请先保存当前配置')
      if(s.provider!=='local'&&!confirm('将本分支的人格、记忆和当次输入发至 '+s.base+'，确认使用？'))return
      await api('switch',{slot:id});await refresh()
      $('dialog').close();notify('当前使用 '+s.name)
    })
  }
}
function phoneHelp(){
  modal('记忆只有 4KB · 手机版 2.0','<h3>遗忘与自我</h3><p>在底部点「遗忘 → 告别样本」。创建独立样本后，先做固定五问或情境三问，再逐层抽象，重做同一组题。档案馆可选择旧原文交还给它。人格分叉可以给同一个我五种经历。</p><h3>01　选择模型</h3><p>离线模式可直接下载、局域网接收或手选 GGUF。也可打开 API 配置，选择已有云端槽位或新建，助手按模板填参。真实密钥需你确认。保存后用 Ping、Dry-run 测试并切换。云端请求可能计费。</p><h3>02　观察记忆</h3><p>对话只带固定人格、当前的记忆原文和这一条输入。点上方字节条查看记忆与日志。自主取舍可切换到人工干预，确认或驳回每条提案。</p><h3>03　重走一条分支</h3><p>在回放页查看历史差异，从变更前或变更后创建独立分支。人格探针可以跨分支对比，不改变记忆。</p><h3>04　保留档案</h3><p>点顶部「局域网」可与电脑直传记忆或离线模型。分支菜单也能导入、导出记忆文件。每台设备独立保存。卸载会清除档案和导入的模型。可在记忆页导出含历史信息的文本报告。报告不能恢复数据库。</p><h3>组件</h3><p>离线推理使用 llama.cpp，二维码识别使用 ZXing。</p><div class="row actions"><button class="outline" id="license">开源许可</button><button class="primary" id="setup">模型配置</button></div>')
  $('setup').onclick=()=>settings(B.slot)
  $('license').onclick=()=>run(async()=>{const x=await phoneCall('license',{});modal('开源许可','<div class="pre">'+esc(x.text)+'</div>')})
}
$('input').addEventListener('focus',()=>document.body.classList.add('typing'))
$('input').addEventListener('blur',()=>document.body.classList.remove('typing'))
function phoneBack(){
  if(document.activeElement===$('input')){$('input').blur();return true}
  if($('dialog').open){if(!busy)$('dialog').close();return true}
  if(currentPage!=='home'){phonePage('home');return true}
  return false
}
phonePage('home')


function phoneLan(){
  modal('局域网直传','<p>手机与电脑接入同一个可信 Wi-Fi。在电脑端打开「局域网」，选方向并生成二维码。只扫描自己电脑上显示的二维码。</p>'+
    '<div class="row actions"><button id="lanPhoto" class="outline">选择二维码图片</button><button class="primary" id="lanScan">扫描二维码</button></div>'+
    '<details><summary>也可以粘贴配对串</summary><label>配对串<textarea rows="3" id="pairText" autocomplete="off"></textarea></label><button id="readPair" class="outline">读取配对串</button></details>')
  $('lanScan').onclick=()=>run(async()=>showPair((await phoneCall('scan',{})).code))
  $('lanPhoto').onclick=()=>run(async()=>showPair((await phoneCall('photo',{})).code))
  $('readPair').onclick=()=>run(async()=>showPair($('pairText').value.trim()))
}
function showPair(code){
  if(!/^M4K1\|(send|receive|model)\|(?:\d{1,3}\.){3}\d{1,3}\|\d{4,5}\|[a-f0-9]{64}\|[a-zA-Z0-9_-]{43}$/.test(code))throw Error('格式不正确，请重新从电脑端配对。')
  const [,mode,ip,port]=code.split('|')
  const title={send:'从电脑接收记忆',receive:'发送记忆到电脑',model:'从电脑接收离线模型'}[mode]
  const explanation={send:'接收后会先预览，确认才新建分支。',receive:'仅发送当前人格、容量与记忆。不会发送密钥和对话记录。',model:'将接收约 2.50 GB，连接期间请保持前台，确保手机内部可用空间不少于 2.6 GB。完成后会重新核对文件。'}[mode]
  modal(title,'<p>目标电脑　'+esc(ip)+':'+esc(port)+'</p><p>'+explanation+'</p>'+
    (mode==='receive'?'<h3>人格</h3><div class="pre">'+esc(B.persona)+'</div><h3>记忆 · '+S.used+' B</h3><div class="pre">'+esc(B.memory||'（空记忆）')+'</div>':'')+
    '<div class="row actions"><button id="lanGo" class="primary">确认'+(mode==='receive'?'发送':'接收')+'</button></div>')
  $('lanGo').onclick=()=>run(async()=>{
    const payload=mode==='receive'?{format:'memory4k-1',persona:B.persona,cap:B.cap,memory:B.memory}:undefined
    const result=await phoneCall('lan',{code,payload})
    if(mode==='send'){showMemoryImport(result.text,'lan');return}
    if(mode==='receive')modal('发送完成','<p>请在电脑上预览并确认导入。</p>')
    else{
      await refresh()
      settings(S.slots.find(s=>s.provider==='local')?.id||0)
      notify('模型传输与校验完成，可用 Ping 测试。',false,true)
    }
  },'正在连接已配对的电脑…')
}

