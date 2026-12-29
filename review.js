'use strict'
// All inspection is local to the experimenter. Replay creates a new branch by event ID.
let selectedEvent,reviewById,latestChange,eventsById,shown=[]
function indexReviews(){
  eventsById=new Map(S.events.map(e=>[e.id,e]))
  reviewById=new Map(S.reviews.map(r=>[r.proposal,r]))
  latestChange=S.events.findLast(e=>e.after!==e.before)?.id||0
}
function verdict(e){
  if(e.proposal==null)return ''
  return reviewById.get(e.id)?.verdict||(latestChange>e.id||e.before!==B.memory?'已过期':'待审核')
}
function reviewButtons(e){
  const status=verdict(e)
  if(!status)return ''
  if(status!=='待审核'||!B.manual)return '<small>'+status+(status==='待审核'?' · 请切换人工干预':'')+'</small>'
  return '<button class="outline" data-accept="'+e.id+'">审核提案</button><button data-reject="'+e.id+'">驳回</button>'
}
function sourceName(){
  const parent=S.branches.find(x=>x.id===B.parent)
  if(!parent)return '独立起点'
  const o=S.origin
  return '源自 '+parent.name+(!o?'':o.point==='current'?' · 版本 '+o.source_rev:' · #'+o.source+(o.point==='before'?' 变更前':' 变更后'))
}
function refreshHistory(reset){
  if(reset||$('timeline').hidden){
    $('search').value=''
    $('filter').value='all'
    selectedEvent=null
  }
  $('lineage').textContent=sourceName()
  const changed=S.events.filter(e=>e.before!==e.after)
  const values=[bytes(S.events[0]?.before??B.memory),...S.events.map(e=>bytes(e.after))]
  const peak=values.reduce((a,b)=>Math.max(a,b),0)
  const metrics=[['当前占用',S.used+' B'],['峰值占用',peak+' B'],['记忆变更',changed.length+' 次'],['待审核',S.events.filter(e=>verdict(e)==='待审核').length+' 条']]
  $('metrics').innerHTML=metrics.map(([name,value])=>'<div><small>'+name+'</small><b>'+value+'</b></div>').join('')
  const scale=Math.min(B.cap,Math.max(64,Math.ceil(peak/64)*64))
  const pts=values.map((v,i)=>(i*1000/Math.max(1,values.length-1)).toFixed(2)+','+(79-v/scale*76).toFixed(2)).join(' ')
  $('chart').innerHTML=S.events.length?'<svg viewBox="0 0 1000 82" preserveAspectRatio="none" role="img" aria-label="按决策顺序显示字节占用"><path d="M0 3H1000 M0 41H1000 M0 79H1000" stroke="#d5e2d8" stroke-dasharray="5 4"/><polygon points="0,79 '+pts+' 1000,79" fill="#d5efd5"/><polyline points="'+pts+'" stroke="#207359" stroke-width="2.5" fill="none" vector-effect="non-scaling-stroke"/><line id="cursorLine" y1="0" y2="82" stroke="#c66132" stroke-width="2"/></svg><div class="row"><small>起点 '+values[0]+' B</small><span class="spacer"></span><small>纵轴上限 '+scale+' B　容量 '+B.cap+' B · 共 '+S.events.length+' 条决策</small></div>':''
  listEvents()
}
function listEvents(){
  const q=$('search').value.trim().toLowerCase(),kind=$('filter').value
  shown=S.events.filter(e=>{
    if(kind==='changed'&&e.before===e.after)return false
    if(kind==='lost'&&(!e.before||e.after.includes(e.before)))return false
    if(kind==='pending'&&verdict(e)!=='待审核')return false
    return !q||['#'+e.id,e.action,e.input,e.reply,e.reason,e.before,e.after,e.proposal].some(x=>x?.toLowerCase().includes(q))
  }).reverse()
  if(!shown.some(e=>e.id===selectedEvent))selectedEvent=shown[0]?.id
  $('eventList').innerHTML=shown.map(e=>{
    const delta=bytes(e.after)-bytes(e.before)
    return '<button data-event="'+e.id+'"><span class="row"><b>#'+e.id+'　'+esc(verdict(e)||e.action)+'</b><span class="spacer"></span><small>'+ (delta>0?'+':'')+delta+' B</small></span><span>'+esc(e.input||e.reason)+'</span><small>'+esc(e.stamp.replace('T',' '))+'</small></button>'
  }).join('')||empty(S.events.length?'没有匹配的决策':'还没有记录')
  showEvent()
}
function showEvent(){
  const e=eventsById.get(selectedEvent)
  document.querySelectorAll('[data-event]').forEach(btn=>btn.classList.toggle('chosen',Number(btn.dataset.event)===selectedEvent))
  if($('cursorLine')){
    const x=Math.min(999,1000*(S.events.indexOf(e)+1)/S.events.length)
    $('cursorLine').setAttribute('x1',x);$('cursorLine').setAttribute('x2',x)
    $('cursorLine').style.display=e?'':'none'
  }
  if(!e){
    $('detail').innerHTML=empty(S.events.length?'换一个关键词或筛选条件试试':'发送第一条消息后，就能在这里逐轮回放。')+'<button class="outline centerBtn" id="goChat">返回对话</button>'
    $('goChat').onclick=()=>pageTab('home')
    return
  }
  const related=S.reviews.find(r=>r.resolution===e.id||r.proposal===e.id)
  const other=related&&(related.resolution===e.id?related.proposal:related.resolution)
  const block=(title,text)=>'<h3>'+title+'</h3><div class="pre">'+esc(text||'（空）')+'</div>'
  $('detail').innerHTML='<div class="row wrap"><h2>#'+e.id+'　'+esc(e.action)+'</h2><span class="spacer"></span><small>'+bytes(e.before)+' B → '+bytes(e.after)+' B</small></div>'+
    '<small>'+esc(e.model)+' · '+esc(e.stamp.replace('T',' '))+'</small>'+
    '<p class="why">'+esc(e.reason)+'</p>'+
    (related?'<button class="outline" data-open="'+other+'">关联决策 #'+other+' · '+esc(related.verdict)+'</button>':'')+
    (e.input?block('本轮输入',e.input)+block('模型回复',e.reply):'')+
    '<h3>实际记忆差异</h3>'+(diff(e.before,e.after)||'<small>记忆维持原样</small>')+
    (e.proposal!=null?'<h3>原始提案差异</h3>'+diff(e.before,e.proposal)+'<div class="row reviewButtons">'+reviewButtons(e)+'</div>':'')+
    '<details><summary>查看完整记忆与固定人格</summary>'+block('固定人格',B.persona)+block(e.input?'本轮注入的记忆':'变更前',e.before)+block('变更后',e.after)+'</details>'+
    '<div class="row actions"><button class="outline" data-replay="before">从变更前分支</button><button class="primary" data-replay="after">从变更后分支</button></div>'
}
$('search').oninput=$('filter').onchange=listEvents
$('chart').onclick=ev=>{
  if(!S.events.length)return
  const r=$('chart').getBoundingClientRect()
  const i=Math.round((ev.clientX-r.left)/r.width*S.events.length)-1
  openEvent(S.events[Math.max(0,Math.min(S.events.length-1,i))].id)
}
function openEvent(id){
  $('filter').value='all';$('search').value=''
  selectedEvent=id
  pageTab('history')
  listEvents()
  document.querySelector('#eventList .chosen')?.scrollIntoView({block:'nearest'})
}
function replay(point){
  const e=eventsById.get(selectedEvent)
  const when=point==='before'?'变更前':'变更后'
  modal('从 #'+e.id+' '+when+'创建分支','<p>复制当时的记忆和固定人格。沿用当前槽位与干预模式，重新计龄并关闭时间衰减。原分支保持不变。</p><div class="pre">'+esc(e[point]||'（空记忆）')+'</div><label>新分支名称<input id="replayName" maxlength="40"></label><div class="actions row"><button class="primary" id="confirmReplay">创建并进入对话</button></div>')
  $('replayName').value=B.name.slice(0,20)+' · #'+e.id+when
  $('confirmReplay').onclick=()=>run(async()=>{
    const result=await api('replay',{event:e.id,point,name:$('replayName').value})
    await refresh(result.branch)
    $('dialog').close();pageTab('home');$('memo').click()
    notify('已创建独立分支，原分支保持不变')
  })
}
document.addEventListener('click',ev=>{
  const target=ev.target.closest('button')
  if(!target||busy)return
  const d=target.dataset
  if(d.open)openEvent(+d.open)
  if(d.event){selectedEvent=+d.event;showEvent()}
  if(d.replay)replay(d.replay)
  if(d.reject){
    modal('驳回提案 #'+d.reject,'<p>保留原记忆与提案原文，记录驳回决定。</p><label>理由（可选）<input id="rejectReason" maxlength="180"></label><div class="row actions"><button class="primary" id="rejectNow">确认驳回</button></div>')
    $('rejectNow').onclick=()=>run(async()=>{
      await api('reject',{proposal:+d.reject,reason:$('rejectReason').value})
      await refresh();$('dialog').close();notify('已驳回，记忆未变')
    })
  }
})


function unsupported(s,text,question){
  // Do not treat hypothetical dialogue in the disagreement prompt as a past quote.
  if(question===S.probes[3])return []
  const known=[s.persona,s.memory]
  const quotes=[...text.matchAll(/“([^”\n]{2,100})”|「([^」\n]{2,100})」|"([^"\n]{2,100})"/gu)].map(m=>m[1]||m[2]||m[3])
  return [...new Set(quotes.filter(q=>!known.some(k=>k.includes(q))))]
}
function chosenShots(){
  return ['shotA','shotB'].map(id=>S.shots.find(r=>r.id===+$(id).value))
}
function compare(){
  const [a,b]=chosenShots()
  const paired=a&&b&&a.id!==b.id
  const comparable=paired&&JSON.stringify(a.questions)===JSON.stringify(b.questions)
  $('downloadPair').hidden=!paired
  const fmt=s=>'<div><small>'+esc(s.model)+' · '+bytes(s.memory)+' / '+s.cap+' B</small><details><summary>当时的人格与记忆</summary><div class="pre">'+esc(s.persona+'\n'+s.memory)+'</div></details></div>'
  const answer=(s,i)=>{
    const value=s.answers[i]
    const clues=unsupported(s,value,s.questions[i])
    return '<div class="answer">'+esc(value)+(clues.length?'<div class="warning">请核查引文 · 人格与记忆中未逐字出现<br>'+esc(clues.join('、'))+'</div>':'')+'</div>'
  }
  let header=!a?empty('还没有快照，运行一次建立基线'):'<div class="compare">'+fmt(a)+fmt(b)+'</div>'
  if(a&&!paired)header+='<p>当前两栏为同一快照。可在更多对话后再次采样。</p>'
  if(paired&&!comparable){
    $('results').innerHTML=header+'<p>两次问题不一致，已取消逐项对照。可以导出各自的完整问答。</p>'
    return
  }
  if(comparable){
    const deltas=['persona','model','cap','memory'].map((key,i)=>['人格','模型标识','容量','记忆'][i]+(a[key]===b[key]?'相同':'不同'))
    header+='<div class="why">'+deltas.join(' · ')+'　'+a.answers.filter((v,i)=>v!==b.answers[i]).length+' / '+a.answers.length+' 组回答有变化</div>'
    if(a.memory!==b.memory)header+='<details open><summary>长期记忆差异 · A → B</summary>'+diff(a.memory,b.memory)+'</details>'
  }
  $('results').innerHTML=header+(a?.questions||S.probes).map((q,i)=>'<h3>0'+(i+1)+'　'+esc(q)+(comparable?'<small class="tag">'+(a.answers[i]===b.answers[i]?'逐字相同':'回答变化')+'</small>':'')+'</h3>'+(!a?'':'<div class="compare">'+answer(a,i)+answer(b,i)+'</div>')).join('')
}
$('pair').onclick=()=>{
  const others=S.branches.filter(r=>r.id!==B.id)
  const describe=r=>{
    const s=S.slots.find(t=>t.id===r.slot)
    return r.name+' · '+s.name+' · '+s.base
  }
  modal('双分支对照','<p>两个分支各运行四个独立问题。仅向各自槽位发送对应人格、记忆和当前问题。共八次推理，外部请求可能计费。</p><h3>分支 A</h3><div class="pre">'+esc(describe(B))+'</div><label>分支 B<select id="other">'+opts(others,B.parent)+'</select></label><div class="pre" id="destination"></div><div class="row actions"><button id="runPair" class="primary">确认运行两组快照</button></div>')
  const other=()=>others.find(r=>r.id===+$('other').value)
  $('other').onchange=()=>$('destination').textContent=describe(other())
  $('other').onchange()
  $('runPair').onclick=()=>run(async()=>{
    const target=other()
    const result=await api('probe',{other:target.id,otherRev:target.rev})
    await refresh()
    $('shotA').value=result.shots[0];$('shotB').value=result.shots[1]
    compare();$('dialog').close();notify('两组快照已保存，记忆与对话未改变')
  },'正在分别运行两组固定探针…')
}
$('downloadPair').onclick=()=>{
  const [left,right]=chosenShots()
  const summary=JSON.stringify(left.questions)===JSON.stringify(right.questions)?
    left.answers.filter((v,i)=>v!==right.answers[i]).length+' / '+left.answers.length+' 组回答有变化':'问题集不同，未统计变化'
  const body=chosenShots().map((s,i)=>{
    const name=S.branches.find(t=>t.id===s.branch).name
    return [[i?'B':'A',name,'#'+s.id,s.stamp,s.model].join(' · '),s.persona,
      bytes(s.memory)+' / '+s.cap+' B',s.memory,
      ...s.questions.map((q,n)=>{
        const clues=unsupported(s,s.answers[n],q)
        return q+'\n'+s.answers[n]+(clues.length?'\n请核查未逐字出现的引文　'+clues.join('、'):'')
      })].join('\n\n')
  })
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob(['\ufeff记忆只有 4KB · 探针对照\n'+summary+'\n\n'+body.join('\n\n————\n\n')],{type:'text/plain;charset=utf-8'}))
  a.download='探针对照-'+$('shotA').value+'-'+$('shotB').value+'.txt'
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}

