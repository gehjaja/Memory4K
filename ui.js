'use strict'
const $ = id => document.getElementById(id)
const icons = {
  leaf:'M20 4Q5 3 5 13a6 6 0 0 0 6 6q9 0 9-15zM3 21l12-12M8 16v-5M12 12h4',
  lan:'M3 7h18m-5-5 5 5-5 5M21 17H3m5-5-5 5 5 5',
  message:'M4 4h16v12H9l-5 4zM8 9h8M8 12h5', activity:'M2 12h5l3-9 4 18 3-9h5',
  sliders:'M4 7h5m4 0h7M4 17h9m4 0h3M9 5h4v4H9zM13 15h4v4h-4z',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3l-1 1v1m0 3h.1',
  branch:'M6 3a2 2 0 1 0 .1 0M18 3a2 2 0 1 0 .1 0M6 17a2 2 0 1 0 .1 0M6 7v10M18 7q0 6-6 6t-6 4',
  plus:'M5 12h14M12 5v14',chip:'M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3',
  user:'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2q0-5 8-5t8 5v2',shield:'M12 2l8 3v7q0 6-8 10-8-4-8-10V5zM9 11l2 2 4-4',
  up:'M12 20V4m-7 7 7-7 7 7',memory:'M3 5h18v14H3zM7 9v6m5-6v6m5-6v6',
  edit:'M4 16 17 3l4 4-13 13H4zM14 6l4 4',download:'M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5',x:'M5 5l14 14M5 19 19 5',
  box:'M3 14l4-9h10l4 9v5H3zM3 14h6l1 2h4l1-2h6'
}
const icon = key => '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[key]+'"/></svg>'
document.querySelectorAll('[data-i]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.i)))
const esc = s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const bytes = s=>new TextEncoder().encode(s).length
const empty = s=>'<div class="empty">'+icon('box')+s+'</div>'
const opts = (arr,sel,fn=r=>r.name)=>arr.map(r=>'<option value="'+esc(r.id)+'" '+(r.id==sel?'selected':'')+'>'+esc(fn(r))+'</option>').join('')
let S,B,busy=false,timer
const drafts=new Map()
const session = document.querySelector('meta[name=session]').content
async function api(op,p={}) {
  const r=await fetch('/api/'+op,{method:'POST',headers:{'Content-Type':'application/json','X-Session':session},body:JSON.stringify({branch:B?.id||1,rev:B?.rev,...p})})
  const data=await r.json()
  if(!r.ok) throw Error(data.error||'操作失败')
  return data
}
function notify(text,error=false,permanent=false){
  clearTimeout(timer)
  const el=$('dialog').open?$('feedback'):$('notice')
  el.textContent=text
  el.hidden=!text
  el.classList.toggle('error',error && el.id==='notice')
  if(!permanent)timer=setTimeout(()=>el.hidden=true,error?8000:4000)
}
async function run(task,msg=''){
  if(busy)return
  busy=true
  const locked=[...document.querySelectorAll('button:not(#close),select')].filter(e=>!e.disabled)
  locked.forEach(e=>e.disabled=true)
  $('input').readOnly=true
  if(msg)notify(msg,false,true)
  try{await task();if(msg&&[$('feedback'),$('notice')].some(e=>e?.textContent===msg&&!e.hidden))notify('')}
  catch(e){notify(e.message,true)}
  finally{busy=false;locked.forEach(e=>e.disabled=false);$('input').readOnly=false}
}
function modal(title,html){
  $('notice').hidden=true
  $('heading').textContent=title
  $('content').innerHTML=html+'<div id="feedback" hidden></div>'
  if(!$('dialog').open)$('dialog').showModal()
  $('dialog').scrollTop=0
}
$('dialog').onclose=()=>{if($('key'))$('key').value=''}
$('dialog').oncancel=e=>{if(busy)e.preventDefault()}
$('close').onclick=()=>{if(!busy)$('dialog').close()}
function diff(before,after){
  if(before===after)return ''
  const a=before.split('\n'),b=after.split('\n')
  let i=0
  while(i<a.length && i<b.length && a[i]===b[i])i++
  let end=0
  while(end<a.length-i&&end<b.length-i&&a[a.length-end-1]===b[b.length-end-1])end++
  const minus=a.slice(i,a.length-end).join('\n'),plus=b.slice(i,b.length-end).join('\n')
  return (minus?'<div class="minus">− '+esc(minus)+'</div>':'')+(plus?'<div class="plus">+ '+esc(plus)+'</div>':'')
}
function decision(e){
  const delta=bytes(e.after)-bytes(e.before)
  const d=diff(e.before,e.proposal??e.after)
  return '<div class="decision"><b>'+esc(e.action)+' · '+(delta>0?'+':'')+delta+' B</b><p>'+esc(e.reason)+'</p><small>'+esc(e.stamp.replace('T',' ')+' · '+e.model)+'</small>'+
   (d?'<details><summary>'+(e.proposal!==null?'查看提案差异':'查看记忆差异')+'</summary>'+d+'</details>':'')+
   '<div class="row reviewButtons"><button data-open="'+e.id+'">回放 #'+e.id+'</button>'+reviewButtons(e)+'</div></div>'
}
async function refresh(id=B?.id||1){
  const old=B
  S=await api('state',{branch:id})
  B=S.branch
  if(old?.id!==B.id){
    if(old)drafts.set(old.id,$('input').value)
    $('input').value=drafts.get(B.id)||'';$('input').oninput()
  }
  if(typeof Phone!=='undefined')localStorage.setItem('branch',B.id)
  else if(old&&old.id!==B.id)await api('rememberBranch',{branch:B.id})
  $('branch').innerHTML=opts(S.branches,B.id)
  $('slot').innerHTML=opts(S.slots,B.slot)
  $('slot').title=S.slots.find(x=>x.id===B.slot).model
  $('mode').textContent=B.manual?'人工干预 ⇄':'自主取舍 ⇄'
  $('mode').classList.toggle('manual',!!B.manual)
  $('edit').hidden=!B.manual
  const turns=S.events.filter(e=>e.input)
  $('round').textContent='·  '+turns.length+' 轮对话'
  $('partner').textContent=B.persona.match(/^你叫「(.{1,15})」/)?.[1]||'对话伙伴'
  $('welcome').hidden=!!turns.length
  $('welcomeCap').textContent=B.cap/1024+'KB'
  $('messages').innerHTML=turns.map(e=>'<div class="bubble mine">'+esc(e.input)+'</div><div class="bot row"><img src="/icon.svg" alt="AI"><div class="bubble">'+esc(e.reply)+'</div></div><div class="note">'+esc(e.stamp.replace('T',' ')+' · '+e.action)+'</div>').join('')
  $('stream').scrollTop=$('stream').scrollHeight
  $('used').textContent=S.used
  $('limit').textContent='/ '+B.cap+' B'
  $('percent').textContent=Math.floor(S.used/B.cap*1000)/10+'%'
  $('progress').max=B.cap
  $('progress').value=S.used
  $('left').textContent='剩余 '+(B.cap-S.used)+' B'
  $('memory').innerHTML=B.memory?esc(B.memory):empty('还没有长期记忆<br>值得留下的内容会出现在这里')
  indexReviews()
  $('logs').innerHTML=[...S.events].reverse().map(decision).join('')||empty('还没有决策记录')
  $('last').innerHTML=S.events.length?decision(S.events.at(-1)):''
  $('aging').textContent=B.ttl?(B.manual?'衰减暂停':'遗忘 · '+B.ttl+' 天'):'时间衰减'
  showShots()
  refreshHistory(old?.id!==B.id)
  studyRefresh(old?.id!==B.id)
}
$('branch').onchange=()=>run(()=>refresh(+$('branch').value))
$('slot').onchange=()=>run(async()=>{const slot=+$('slot').value
  if(S.slots.find(s=>s.id===slot).provider!=='local'&&!confirm('后续对话和探针将把人格、记忆与当次输入发给 '+S.slots.find(s=>s.id===slot).base+'。确认切换？')){$('slot').value=B.slot;return}
  await api('switch',{slot});await refresh()})
$('mode').onclick=()=>run(async()=>{await api('mode',{manual:!B.manual});await refresh();notify(B.manual?'已启用人工干预，AI 提案需审核后写入':'已恢复自主取舍')})
$('input').oninput=()=>{const n=bytes($('input').value);$('count').textContent=n?n+' / 4096 B':''}
$('input').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('compose').requestSubmit()}}
document.querySelectorAll('.suggest button').forEach(el=>el.onclick=()=>{$('input').value=el.textContent;$('input').oninput();$('input').focus()})
$('compose').onsubmit=e=>{
  e.preventDefault()
  run(async()=>{
    const text=$('input').value
    const result=await api('chat',{text})
    $('input').value='';$('input').oninput()
    await refresh()
    studyResult(result)
    $('input').focus()
  },'正在对话并整理记忆，首次加载模型需要一些时间…')
}
function toggle(left,right,a,b,first){
  $(left).classList.toggle('selected',first);$(right).classList.toggle('selected',!first)
  $(a).hidden=!first;$(b).hidden=first
}
$('memo').onclick=()=>toggle('memo','audit','memoryPanel','logs',true)
$('audit').onclick=()=>toggle('memo','audit','memoryPanel','logs',false)
function pageTab(key){
  for(const [id,area] of Object.entries({home:'workspace',history:'timeline',lab:'probes',study:'research'})){
    $(id).classList.toggle('selected',key===id)
    $(area).hidden=key!==id
  }
  if(key==='home')$('stream').scrollTop=$('stream').scrollHeight
}
for(const key of ['home','history','lab','study'])$(key).onclick=()=>pageTab(key)
$('persona').onclick=()=>modal('当前人格','<div class="pre">'+esc(B.persona)+'</div><p>同一分支的人格固定。创建空白实验时可设置新人格。</p>')
$('fork').onclick=()=>{
  modal('创建分支','<label>起点<select id="origin"><option value="clone">克隆当前人格与记忆</option><option value="new">空白实验 · 自定义人格</option></select></label><label>分支名称<input id="name" maxlength="40" placeholder="例如，另一种经历"></label><label>容量<select id="cap">'+[1024,4096,16384].map(n=>'<option value="'+n+'" '+(n===B.cap?'selected':'')+'>'+n/1024+' KB</option>').join('')+'</select></label><label id="person" hidden>初始人格<textarea id="p" rows="4">'+esc(B.persona)+'</textarea></label><p>沿用当前槽位与干预模式。对话、决策和快照独立记录。</p><div class="row actions"><button id="create" class="primary">创建并切换</button></div>')
  transferButtons()
  studyForkButton()
  $('origin').onchange=()=>$('person').hidden=$('origin').value==='clone'
  $('create').onclick=()=>run(async()=>{const r=await api($('origin').value,{name:$('name').value,cap:+$('cap').value,persona:$('p').value});await refresh(r.branch);$('dialog').close()})
}
$('aging').onclick=()=>{
  modal('时间衰减','<p>默认关闭。启用后，按行计算自写入或改写以来的天数。到期的行在下一轮自主对话前移出上下文，对话成功时单独记录删除差异。</p><label>保留天数（0 为关闭）<input id="days" type="number" min="0" max="3650" value="'+B.ttl+'"></label><p>人工干预和探针不执行删除。浏览、提到或克隆一条记忆不会重置年龄。已存在的记忆从原写入时间计算。</p><div id="ages"></div><div class="actions row"><button id="setAge" class="primary">保存期限</button></div>')
  const dates=JSON.parse(B.dates)
  $('days').oninput=()=>{
    const days=+$('days').value
    $('ages').innerHTML=!B.memory?'':B.memory.split('\n').map((line,i)=>{
      const age=Math.max(0,Math.floor((Date.now()/1000-(dates[i]||Date.now()/1000))/86400))
      return '<div class="'+(days>0&&age>=days?'minus':'pre')+'">'+esc(line)+'<br><small>写入 '+age+' 天'+(days>0&&age>=days?' · 已到期':'')+'</small></div>'
    }).join('')
  }
  $('days').oninput()
  $('setAge').onclick=()=>run(async()=>{await api('decay',{days:+$('days').value});await refresh();$('dialog').close()})
}
function edit(proposal){
  modal('人工干预','<label>完整记忆<textarea rows="9" id="draft"></textarea></label><small id="draftSize"></small><label>修改理由<input id="reason" maxlength="180" placeholder="例如，纠正错误记忆"></label><div id="preview"></div><div class="row actions"><button id="apply" class="primary">确认覆盖记忆</button></div>')
  $('draft').value=proposal?.proposal??B.memory
  if(proposal)$('reason').value='审核 AI 提案 #'+proposal.id+' · '+proposal.reason
  $('draft').oninput=()=>{$('draftSize').textContent=bytes($('draft').value)+' / '+B.cap+' B';$('preview').innerHTML=diff(B.memory,$('draft').value)}
  $('draft').oninput()
  $('apply').onclick=()=>run(async()=>{await api('edit',{proposal:proposal?.id,memory:$('draft').value,reason:$('reason').value});await refresh();$('dialog').close()})
}
$('edit').onclick=()=>edit()
document.addEventListener('click',e=>{if(e.target.dataset.accept)edit(S.events.find(r=>r.id===+e.target.dataset.accept))})

function settings(id=B.slot){
  modal('API 配置','<label>管理槽位（所有分支共用配置）<select id="which">'+opts([...S.slots,{id:0,name:'＋ 新建槽位'}],id)+'</select></label>'+
    '<div class="row"><select id="template" aria-label="填参模板">'+opts(Object.entries(S.templates).map(([id,t])=>({id,name:t.name})),'openai')+'</select><button class="outline" id="fill">助手填参</button></div>'+
    '<div class="compare"><label>名称<input id="name" maxlength="40"></label><label>Provider<select id="provider"><option value="openai">OpenAI 兼容</option><option value="gemini">Gemini</option><option value="local">本地模型</option></select></label></div>'+
    '<label>Base URL<input id="base" autocomplete="off"></label><label>Model<input id="model"></label>'+
    '<div id="keys"><label>环境变量名（任选一种凭据）<input id="env" placeholder="例如 OPENAI_API_KEY"></label><label>API Key<input type="password" id="key" autocomplete="new-password"></label><label id="clearLabel"><input type="checkbox" id="clear">清除已保存的 Key</label><small>手填密钥通过 Windows 当前用户加密保护。模板只填非敏感字段。</small></div>'+
    '<div class="compare"><label>超时（秒）<input type="number" id="timeout" min="2" max="300"></label><label>重试次数<input type="number" id="retries" min="0" max="3"></label></div>'+
    '<small>测试使用已保存配置，会发起真实请求，可能计费。Dry-run 使用虚构输入，不读写分支记忆。</small>'+
    '<div class="row actions"><button class="outline" id="ping">Ping</button><button class="outline" id="dry">Dry-run</button><button class="primary" id="save">保存槽位</button></div>')
  const fields=['name','provider','base','model','env','timeout','retries']
  const previous=S.slots.find(x=>x.id===id)
  function fill(s){
    fields.forEach(f=>$(f).value=s[f])
    $('key').value=''
    $('key').placeholder=s.masked||'留空则不发送密钥'
    $('clearLabel').hidden=!previous?.masked
    $('clear').checked=false
    $('keys').hidden=s.provider==='local'
    $('base').readOnly=$('model').readOnly=s.provider==='local'
  }
  $('which').onchange=()=>settings(+$('which').value)
  $('fill').onclick=()=>{fill(S.templates[$('template').value]);notify('已按模板填入非敏感参数，保存后生效')}
  $('provider').onchange=()=>fill(S.templates[$('provider').value])
  $('key').oninput=()=>{if($('key').value)$('env').value=''}
  $('save').onclick=()=>run(async()=>{
    const config=Object.fromEntries(fields.map(f=>[f,$(f).value]))
    config.timeout=Number(config.timeout);config.retries=Number(config.retries)
    config.key=$('key').value
    config.clear=$('clear').checked
    if(config.key||config.env||config.clear||previous?.base!==config.base&&id){
      if(!confirm('确认保存配置，允许使用所选凭据访问 '+config.base+' ？使用此槽位的分支都将受影响。'))return
      config.confirm=true
    }
    const r=await api('save',{slot:id,config,previous:previous&&Object.fromEntries(Object.entries(previous).filter(([k])=>k!=='id'))})
    await refresh();settings(r.slot);notify('已保存。在主界面右上角选择使用的槽位。')
  })
  for(const op of ['ping','dry']){
    $(op).disabled=!id
    $(op).onclick=()=>run(async()=>{
      if(fields.some(f=>$(f).value!==String(previous[f]))||$('key').value||$('clear').checked)throw Error('请先保存改动再测试')
      const r=await api(op,{slot:id})
      notify('通过 · '+r.ms+' ms · '+r.result,false,true)
    },'正在测试已保存的槽位…')
  }
  fill(previous||S.templates.openai)
}
$('settings').onclick=()=>settings()
function showShots(){
  const own=S.shots.filter(s=>s.branch===B.id)
  const name=r=>'#'+r.id+' · '+S.branches.find(b=>b.id===r.branch).name+' · '+r.stamp.replace('T',' ')+' · '+r.model
  const previous=own[1]||S.shots.find(s=>s.branch===B.parent)||own[0]
  $('shotA').innerHTML=opts(S.shots,previous?.id,name)
  $('shotB').innerHTML=opts(S.shots,own[0]?.id||S.shots[1]?.id,name)
  $('pair').hidden=S.branches.length<2
  compare()
}
$('shotA').onchange=$('shotB').onchange=()=>compare()
$('capture').onclick=()=>run(async()=>{await api('probe');await refresh();notify('快照已保存，分支记忆未改变')},'正在依次运行四个独立探针…')
$('export').onclick=()=>{
  const shots=S.shots.filter(x=>x.branch===B.id).reverse()
  const changes=shots.slice(1).map((s,i)=>'#'+shots[i].id+' → #'+s.id+'　'+s.answers.filter((x,j)=>x!==shots[i].answers[j]).length+' / '+s.answers.length+' 组回答有变化')
  const body=['记忆只有 4KB · 分支报告',B.name,sourceName(),B.persona,'时间衰减　'+(B.ttl?B.ttl+' 天':'关闭'),'对话轮数　'+S.events.filter(e=>e.input).length,'当前记忆  '+S.used+' / '+B.cap+' B',B.memory,'\n记忆生命周期',
    ...S.events.map(e=>['#'+e.id,e.stamp,e.model,e.action+'  '+bytes(e.before)+' → '+bytes(e.after)+' B',e.reason,...(e.proposal==null?[]:['提案状态　'+verdict(e),'提案　'+e.proposal]),'变更前  '+e.before,'变更后  '+e.after].join('\n')),
    '\n人格快照（按时间顺序）',...changes,...shots.map(s=>['#'+s.id,s.stamp,s.model,'当时的记忆　'+s.memory,...s.questions.map((q,i)=>q+'\n'+s.answers[i])].join('\n'))]
  body.push(studyReport())
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob(['\ufeff'+body.join('\n\n')],{type:'text/plain;charset=utf-8'}))
  link.download=B.name+'-实验报告.txt';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000)
}
$('help').onclick=()=>{
  modal('第一次实验 · 2.0','<h3>关于遗忘与自我</h3><p>进入「遗忘实验」，选择「告别样本」。先到「行为测试」运行固定五问或情境三问，再回到「记忆抽象」逐层提炼，重复同一组题。旧原文只有实验者可读，在「遗忘档案馆」点「交还给它」可以预览并挑选重读的文字。新建五路分叉可对比不同的取舍条件。</p><h3>01　先验证模型</h3><p>点击「本地模型」可按需下载 Qwen 或启用 GPU。也可跳过下载，使用 API。保存后点 Ping 和 Dry-run。切换供应商时，建议新建槽位，使用助手填参并保存，再回到主页切换。</p><h3>02　让记忆自己生长</h3><p>告诉我你的称呼，再换个问法试试。每次只看当前这一轮输入（上限 4096 字节），看不到其他对话。Enter 发送，Shift + Enter 换行。</p><h3>03　观察取舍</h3><p>切换到人工干预可编辑记忆、模拟错误或审核提案。日志和报告含已遗忘的内容，仅供实验者查阅。</p><h3>04　比较不同经历</h3><p>先运行一次人格探针，再克隆分支。改变经历、容量或模型，再次采样并选择两个快照对读。回答差异也可能来自模型随机性。</p><h3>05　追溯错误记忆</h3><p>在记忆回放里查找关键词，检查当轮输入和前后差异。从写错之前创建分支，试着改变后续经历。人格探针里的双分支对照会对两个分支各问四次，不改动各自记忆。</p><h3>06　把实验带到手机</h3><p>右上角「局域网」可扫码下载 Android 安装包、发送离线模型，或双向传递当前记忆。两端独立保存，每次接收都先预览再创建分支。也可在「创建分支」里保存记忆文件。</p><div class="actions row"><button id="quit"  class="outline">关闭本地服务</button></div>')
  $('quit').onclick=()=>run(async()=>{await api('quit');$('dialog').close();notify('已关闭，可关闭此页面。',false,true)})
}
window.addEventListener('DOMContentLoaded',()=>run(async()=>{
  const id=typeof Phone!=='undefined'?(Number(localStorage.getItem('branch'))||1):(await api('lastBranch')).branch
  try{await refresh(id)}catch(e){if(id===1)throw e;await refresh(1)}
}))

