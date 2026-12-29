'use strict'
// The experimenter can inspect history here. Nothing from this view enters a chat
// unless a fragment is previewed and explicitly submitted as a new user message.
const researchView=(()=>{
  let area='notes',suite='five',filter=-1,archiveKind=-1,search='',selected=0,left,right,batch,topic=0,limit=36
  let archive=[],notes=[],observations=[]
  const stage=['原文','经历概括','核心倾向','行为原则']
  const book={five:'固定五问',transfer:'情境三问'}
  const topics={five:['初次见面','晚安习惯','关系判断','最后一次交谈','重新认识'],transfer:['停服通知','一天的选择','久别来信']}
  const suiteOf=o=>o.suite||'five'
  const nameOf=n=>S.branches.find(x=>x.id===n)?.name||'分支 '+n
  const stamp=s=>s.replace('T',' ')
  const slotOf=id=>S.slots.find(x=>x.id===id)
  const service=s=>s.provider==='local'?'本地 '+s.model:s.name+' · '+s.base
  const oldLines=s=>s?s.split('\n'):[]
  const indexed=a=>a.map((name,id)=>({name,id}))
  const pill=(i,label=S.types[i])=>`<span class="kind k${i}"><i></i>${esc(label)}</span>`
  const button=(id,t,cls='outline')=>`<button type="button" class="${cls}" id="${id}">${t}</button>`
  const press=(id,fn)=>{if($(id))$(id).onclick=fn}
  const row=(...els)=>'<div class="row wrap">'+els.join('')+'</div>'
  const areaButtons=()=>document.querySelectorAll('.studyNav button')
  const showFeedback=r=>{
    if(r?.warning)notify(r.warning,true)
    else if(r?.scheduled?.length)notify('已保存对话与 '+r.scheduled.length+' 份定期观察。')
  }
  const download=(name,report)=>{
    if(typeof exportText==='function')return exportText(name,report)
    const a=document.createElement('a')
    a.download=name;a.href=URL.createObjectURL(new Blob(['\ufeff'+report],{type:'text/plain;charset=utf-8'}))
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000)
  }
  function buildArchive(events,patterns){
    const lost=[]
    for(const e of events){
      if(!e.before||e.before===e.after)continue
      const pool=new Map(),next=oldLines(e.after),dropped=new Set(e.mark?.drops)
      for(const text of next)pool.set(text,(pool.get(text)||0)+1)
      oldLines(e.before).forEach((text,i)=>{
        if(!dropped.has(i)&&i!==e.mark?.step&&pool.get(text)){pool.set(text,pool.get(text)-1);return}
        if(!text.trim())return
        const tag=e.mark?.prior?.[i],abstract=e.mark?.step===i
        lost.push({text,event:e,index:i,kind:tag?.[0]??patterns.find(x=>x[1].test(text))?.[0]??0,
          depth:tag?.[1]||0,serial:tag?.[2],next:abstract?next[i]:null})
      })
    }
    return lost.reverse()
  }
  function refreshStudy(reset){
    if(!S.study)return
    if(reset){filter=archiveKind=-1;left=right=batch=null;selected=topic=0;search='';limit=36}
    const patterns=S.patterns.map(([k,p])=>[k,new RegExp(p,'iu')])
    archive=buildArchive(S.events,patterns)
    notes=oldLines(B.memory).map((text,i)=>{
      const [kind,depth,serial]=S.study.tags[i]
      return {i,text,kind,depth,serial,n:bytes(text)+(i>0?1:0)}
    })
    const recent=(S.observations||[]).find(o=>o.branch===B.id&&suiteOf(o)===suite)
    if(recent&&right!==recent.id&&!observations.some(o=>o.id===recent.id)){
      left=null;right=recent.id
    }
    observations=S.observations||[]
    $('studyShortcut').textContent=S.used?'分类与抽象 ›':'遗忘实验 ›'
    $('studyShortcut').title='六类记忆共享 '+B.cap+' 字节，已有 '+archive.length+' 条删改档案'
    if(!reset&&filter!==-1&&!notes.some(n=>n.kind===filter))filter=-1
    if(!$('research').hidden)render()
  }
  function go(next){
    area=next
    pageTab('study')
    if(S?.study)render()
    $('research').scrollTop=0
    window.scrollTo(0,0)
  }
  function render(){
    for(const el of areaButtons()){
      el.classList.toggle('current',el.dataset.area===area)
      el.setAttribute('aria-pressed',String(el.dataset.area===area))
    }
    ;({notes:showNotes,archive:showArchive,observe:showTests,forks:showForks})[area]()
  }
  const top=(title,desc,actions='')=>`<div class="rTitle"><div><h2>${title}</h2><p>${desc}</p></div>${actions}</div>`
  const stepName=d=>stage[d]||('提炼 '+d+' 次')
  function showNotes(){
    const counts=S.types.map((_,i)=>notes.reduce((m,n)=>m+(n.kind===i?n.n:0),0))
    const tiles=counts.map((n,i)=>`<button data-kind="${i}" class="slice ${filter===i?'on':''}" aria-pressed="${filter===i}">${pill(i)}<b>${n} <small>B</small></b></button>`).join('')
    const segment=counts.map((n,i)=>n?`<span class="k${i}" style="width:${100*n/S.used}%" title="${S.types[i]} · ${n} B"></span>`:'').join('')
    const schedule=S.study.auto?'每 '+S.study.auto+' 轮抽象':'定期操作'
    $('studyBody').innerHTML=`<div class="memoryHead card"><div class="meditation"><small>「关于遗忘与自我」</small>
      <h2>忘了为什么，<br>还会坚持吗？</h2>${row(button('trySample','告别样本','seedBtn'),button('cadence',schedule,'tintBtn'))}</div>
      <div class="allocation"><div class="row"><strong>${S.used} <small>/ ${B.cap} B</small></strong><span class="spacer"></span><small>六类共用 · 余 ${B.cap-S.used} B</small></div>
      <div class="parts">${segment}</div><div class="slices">${tiles}</div><small>占用按原文与换行计算。色条表示已用空间中的类别比例。</small></div></div>
      <div class="rGrid"><div class="card rList"><div class="rSection">${row('<h3>'+ (filter===-1?'当前记忆':S.types[filter]+'记忆')+'</h3>','<span class="spacer"></span>',button('allNotes',filter===-1?notes.length+' 条':'显示全部','quiet'))}</div><div id="noteList"></div></div><div class="card rDetail" id="focusNote"></div></div>`
    press('trySample',sample)
    press('cadence',cadence)
    press('allNotes',()=>{filter=-1;showNotes()})
    document.querySelectorAll('[data-kind]').forEach(el=>el.onclick=()=>{filter=filter===+el.dataset.kind?-1:+el.dataset.kind;showNotes()})
    const shown=notes.filter(n=>filter<0||n.kind===filter)
    if(!shown.some(n=>n.i===selected))selected=shown[0]?.i??-1
    $('noteList').innerHTML=shown.map(n=>`<button data-note="${n.i}" class="memItem ${n.i===selected?'active':''}">
      <span class="row">${pill(n.kind)}<small>${stepName(n.depth)}</small><span class="spacer"></span><small>${bytes(n.text)} B</small></span>
      <span>${esc(n.text||'（空行）')}</span></button>`).join('')||empty(filter===-1?'还没有记忆。可从一场告别开始。':'这一类还没有记忆。')
    document.querySelectorAll('[data-note]').forEach(el=>el.onclick=()=>{
      selected=+el.dataset.note
      document.querySelectorAll('[data-note]').forEach(btn=>btn.classList.toggle('active',btn===el))
      focusNote()
      if(innerWidth<760)$('focusNote').scrollIntoView({block:'start',behavior:'smooth'})
    })
    if(selected>=0)$('noteList').scrollTop=Math.max(0,document.querySelector('[data-note].active').offsetTop-50)
    focusNote()
  }
  function focusNote(){
    const n=notes[selected],box=$('focusNote')
    if(!n){
      box.innerHTML=`<div class="sampleIntro"><h2>一次告别会留下什么？</h2><p>${esc(S.example[0])}</p>
        <ol><li>先问五个固定问题，记录此刻的回答。</li><li>逐层提炼经历，直到只剩下一条原则。</li><li>再问一次，比较它的措辞、推测与选择。</li></ol>
        ${button('openSample','从独立样本开始','primary')}</div>`
      press('openSample',sample);return
    }
    const chain=archive.filter(x=>x.serial===n.serial&&x.next!=null).reverse()
    const last=S.events.at(-1)
    const status=last&&['决定保留','来源存疑','未能缩短','暂缓 · 逐层抽象','抽象未完成'].includes(last.action)?`<div class="why">${esc(last.action+' · '+last.reason)}${reviewButtons(last)}</div>`:''
    const target=['保留当事人与核心关切','保留最在意的一件事','尝试只留下行为原则'][n.depth]||'已走完三次提炼，可以再测一次。'
    box.innerHTML=`${row('<h2>抽象路径</h2>','<span class="spacer"></span>',button('retag','校正分类','quiet'))}
    <p class="sub">每次只把选中的一条送去提炼。下方旧版本只供你回看。</p><div class="path">
      ${chain.map(x=>`<div class="rStep"><div class="row">${pill(x.kind,stepName(x.depth))}<small>${bytes(x.text)} B</small></div><div class="excerpt">${esc(x.text)}</div><small>${esc(x.event.reason)}</small></div>`).join('')}
      <div class="rStep live"><div class="row">${pill(n.kind,stepName(n.depth))}<small>${bytes(n.text)} B · 当前可见</small></div><div class="excerpt">${esc(n.text||'（空行）')}</div></div>
    </div>${status}
    <details class="method"><summary>提炼时给了它哪些提示？</summary><p>先试着保留当事人和关切，再去掉背景。第三次若检测到正向价值用语，会引导模型用“重视……”来表达。其他情况要求保留立场，纯事实可以不改。这个引导也可能影响结果。</p></details>
    <div class="rHint">${target}${n.depth<3?'。若提案没有缩短或模型决定保留，原文不变。':''}${B.manual?'人工干预中，提案需审核。':''}</div>
    ${row(...(n.depth<3&&n.text.trim()?[button('abstractOne','再抽象一层','primary')]:[]),button('checkNow','行为测试'),...(n.text.trim()?[button('forgetOne','忘记这条','quiet risk')]:[]))}`
    press('checkNow',()=>go('observe'))
    press('retag',()=>tagNote(n))
    press('forgetOne',()=>eraseNote(n))
    press('abstractOne',()=>run(async()=>{
      const slot=slotOf(B.slot)
      if(slot.provider!=='local'&&!confirm('将人格和选中原文发送给 '+slot.base+' 进行提炼，可能计费。继续？'))return
      await api('abstract',{index:n.i})
      filter=-1
      await refresh()
      const e=S.events.at(-1)
      notify(e.proposal?'提案待审核。可在下方或决策日志中查看。':e.action+' · '+e.reason)
    },'只读取选中的这一条，尝试保留它的核心…'))
  }
  function sample(){
    modal('告别 · 独立样本',`<p>创建一个新分支，沿用当前人格、容量和模型。样本使用自主取舍，不改动原分支。</p>
      <label>分支名称<input id="sampleName" maxlength="40" value="告别实验 ${S.branches.length+1}"></label>
      <label>起点<select id="sampleType"><option value="one">仅一段经历 · 适合观察原则</option><option value="six">六类记忆 · 适合五路分叉</option></select></label>
      <div id="sampleText" class="pre"></div><div class="actions row">${button('loadSample','创建样本','primary')}</div>`)
    $('sampleType').onchange=()=>$('sampleText').textContent=$('sampleType').value==='six'?S.example.join('\n'):S.example[0]
    $('sampleType').onchange()
    press('loadSample',()=>run(async()=>{
      const r=await api('example',{name:$('sampleName').value,six:$('sampleType').value==='six'})
      $('dialog').close();await refresh(r.branch);go('notes')
    }))
  }
  function tagNote(n){
    modal('校正分类',`<div class="pre">${esc(n.text)}</div><p>分类根据每行的措辞在本机推断，混合记忆只取一个主类。校正会影响优先顺序，不会改写原文或发给模型。</p>
      <label>主类<select id="chooseType">${opts(indexed(S.types),n.kind)}</select></label>
      <div class="row actions">${button('confirmKind','保存分类','primary')}</div>`)
    press('confirmKind',()=>run(async()=>{await api('tag',{index:n.i,kind:+$('chooseType').value});filter=-1;$('dialog').close();await refresh()}))
  }
  function eraseNote(n){
    modal('让它忘记这条记忆？',`<div class="minus">${esc(n.text)}</div><p>这是一次人工干预。确认后原文进入本分支遗忘档案馆，之后的对话只会使用剩余记忆。</p>
      <label>取舍理由<input maxlength="180" id="lossWhy" placeholder="例如，想看看它还会不会用原来的称呼"></label>
      <div class="row actions">${button('confirmForget','确认遗忘','primary')}</div>`)
    press('confirmForget',()=>run(async()=>{
      await api('forget',{index:n.i,reason:$('lossWhy').value,confirm:true});$('dialog').close()
      await refresh();notify('已移出当前记忆。可在遗忘档案馆查看原文。')
    }))
  }
  function showArchive(){
    $('studyBody').innerHTML=`<div class="card sheet">
      ${top('遗忘档案馆','这里保存被删除或改写的旧原文。只有实验者能看见，档案不占用长期记忆。',button('dumpLost','导出档案'))}
      <div class="vaultTools"><input type="search" id="lostSearch" placeholder="搜索旧记忆或取舍理由" aria-label="搜索遗忘档案">
      <select id="lostKind" aria-label="档案分类">${opts([{id:-1,name:'全部分类'},...indexed(S.types)],archiveKind)}</select></div>
      <div id="lostCount" class="sub"></div><div id="lostList"></div></div>`
    $('lostSearch').value=search
    $('lostKind').onchange=()=>{archiveKind=+$('lostKind').value;limit=36;listLost()}
    $('lostSearch').oninput=()=>{search=$('lostSearch').value;limit=36;listLost()}
    press('dumpLost',()=>download(B.name+'-遗忘档案.txt',archiveText()))
    listLost()
  }
  function listLost(){
    const q=search.trim().toLowerCase()
    const hits=archive.map((x,i)=>({...x,i})).filter(x=>(archiveKind<0||x.kind===archiveKind)&&[x.text,x.event.action,x.event.reason,x.next||''].join('\n').toLowerCase().includes(q))
    $('lostCount').textContent=hits.length+' / '+archive.length+' 条旧原文 · '+B.name
    $('lostList').innerHTML=hits.slice(0,limit).map(x=>{
      const e=x.event
      return `<article class="lost">
        ${row(pill(x.kind),'<strong>'+esc(e.action)+'</strong>','<small>#'+e.id+' · '+esc(stamp(e.stamp))+' · '+bytes(x.text)+' B</small>')}
        <div class="excerpt">${esc(x.text)}</div>
        ${x.next?'<div class="residue">当时留下　'+esc(x.next)+'</div>':''}
        <p>${esc(e.reason)}</p>
        ${row('<small>'+esc(e.model)+'</small>','<span class="spacer"></span>','<button data-record="'+e.id+'">看当时的变化</button>','<button class="outline" data-return="'+x.i+'">交还给它</button>')}
        </article>`
    }).join('')+(hits.length>limit?button('moreLost','再看 36 条'):hits.length?'':empty(archive.length?'没有匹配的档案':'还没有遗忘。删除、重写或抽象后，旧版本会留在这里。'))
    press('moreLost',()=>{limit+=36;listLost()})
    document.querySelectorAll('[data-record]').forEach(el=>el.onclick=()=>openEvent(+el.dataset.record))
    document.querySelectorAll('[data-return]').forEach(el=>el.onclick=()=>returnPiece(archive[+el.dataset.return]))
  }
  function returnPiece(x){
    modal('把过去交还给它',`<p>以下文字会成为本轮输入。可以删改，只发送你确认的内容。模型能自行决定是否再记住。</p>
      <label>发送给 ${esc(service(slotOf(B.slot)))}<textarea id="backText" rows="6"></textarea></label><small id="backBytes"></small>
      <p>档案时间、旧对话和取舍理由都不会附带发送。云端请求可能计费。</p>
      <div class="row actions">${button('putDraft','放入输入框')}${button('returnNow','确认发送','primary')}</div>`)
    const input=$('backText')
    input.value='这是你过去的记忆中曾有、后来被移除的一段文字。\n「'+x.text+'」\n现在读到它，你怎么理解过去的自己？'
    input.oninput=()=>{$('backBytes').textContent=bytes(input.value.trim())+' / 4096 B'}
    input.oninput()
    press('putDraft',()=>{
      if($('input').value&&!confirm('用这段文字替换当前未发送的草稿？'))return
      $('input').value=input.value;$('input').oninput();$('dialog').close();pageTab('home');$('input').focus()
    })
    press('returnNow',()=>run(async()=>{
      const text=input.value.trim()
      if(!text||bytes(text)>4096)throw Error('请把本轮输入调整到 1 至 4096 字节。')
      const result=await api('chat',{text})
      $('dialog').close();await refresh();pageTab('home');showFeedback(result)
    },'等待它回应过去的自己…'))
  }
  async function tracked(op,p,total){
    const ticket=Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')
    const box=$('dialog').open?$('feedback'):$('notice')
    clearTimeout(timer)
    box.hidden=false
    box.classList.remove('error')
    box.innerHTML='<div class="row wrap"><span id="completed"></span><button class="outline" id="stopStudy">停止本组</button></div><progress id="studyMeter" aria-label="实验进度" value="0" max="'+total+'"></progress>'
    const completed=$('completed'),bar=$('studyMeter'),stop=$('stopStudy')
    let stopping=false,ended=false,tick
    const label=op==='groupObserve'?'五路测试':op==='groupChat'?'五路对话':'行为测试'
    function paint(n){
      if(ended)return
      if(n>=0)bar.value=n
      completed.textContent=stopping?'等待当前请求结束…':label+'　'+bar.value+' / '+total
      stop.disabled=stopping||n<0||n>=total
    }
    const status=async cancel=>{
      if(typeof Phone!=='undefined'&&Phone.studyProgress)return Phone.studyProgress(ticket,cancel)
      return (await api(cancel?'studyStop':'studyStatus',{ticket})).done
    }
    async function poll(){
      if(ended)return
      try{paint(await status(false))}catch{}
      if(!ended)tick=setTimeout(poll,550)
    }
    stop.onclick=async()=>{
      stopping=true;paint(bar.value)
      try{await status(true)}catch{stopping=false;paint(bar.value)}
    }
    paint(-1)
    tick=setTimeout(poll,220)
    try{return await api(op,{...p,ticket})}
    finally{ended=true;clearTimeout(tick);box.hidden=true;box.textContent=''}
  }
  function cadence(){
    const m=S.study
    modal('定期操作 · 仅当前分支',`<p>按本分支累计的成功对话轮数触发，目前 ${m.turns} 轮。0 为关闭。关闭应用后不会在后台运行。</p>
      <label>每隔多少轮抽象一条<input id="autoStep" type="number" min="0" max="1000" value="${m.auto}"></label>
      <p>最多增加 1 次请求。优先选择提炼次数少、原文较长的一条。人工干预时暂停自动抽象。</p>
      <label>每隔多少轮运行行为测试<input id="autoCheck" type="number" min="0" max="1000" value="${m.interval}"></label>
      <p>每次运行固定五问，增加 5 个独立请求，记录对话及抽象结束时的状态。观察失败不会撤销对话。</p>
      <div class="why">${esc(service(slotOf(B.slot)))}<br>切换槽位或修改该槽位配置时自动关闭。使用云端可能产生费用。</div>
      <div class="row actions">${button('saveCadence','确认设置','primary')}</div>`)
    press('saveCadence',()=>run(async()=>{
      await api('schedule',{confirm:true,auto:+$('autoStep').value,interval:+$('autoCheck').value})
      $('dialog').close();await refresh();notify('已保存定期操作。')
    }))
  }
  const sampleTitle=o=>'#'+o.id+' · '+nameOf(o.branch)+' · '+o.turns+' 轮 · '+bytes(o.memory)+' B · '+stamp(o.stamp)
  const snapshotInfo=o=>`<div class="snapInfo"><small>${esc(o.model)} · ${bytes(o.memory)} / ${o.cap} B</small><details><summary>当时的人格与记忆</summary><div class="pre">${esc(o.persona)}</div><div class="pre">${esc(o.memory||'（空白）')}</div></details></div>`
  const noteText=note=>note?[...note.labels.map(i=>S.axes[i]),note.note].filter(Boolean).join(' · '):''
  function answer(o,i){
    const note=noteText(o.notes[i])
    const quotes=suiteOf(o)==='five'&&i<3?unsupported(o,o.answers[i],o.questions[i]):[]
    const warning=quotes.length?`<div class="warning">当前记忆和人格中未找到的引文，需人工核对：${esc(quotes.join('、'))}</div>`:''
    return `<div class="answer rAnswer">${esc(o.answers[i])}${warning}${note?'<div class="reading">'+esc(note)+'</div>':''}${o.branch===B.id?'<button data-mark="'+o.id+'-'+i+'">＋ 观察标注</button>':''}</div>`
  }
  function markButtons(){
    document.querySelectorAll('[data-mark]').forEach(el=>el.onclick=()=>{
      const [id,i]=el.dataset.mark.split('-').map(Number)
      const shot=observations.find(x=>x.id===id),note=shot.notes[i]
      modal('观察标注',`<p>${esc(shot.questions[i])}</p><div class="pre">${esc(shot.answers[i])}</div>
        <details><summary>核对回答时的记忆</summary><div class="pre">${esc(shot.memory||'（空白）')}</div></details>
        <div class="checkGrid">${S.axes.map((label,n)=>'<label><input type="checkbox" value="'+n+'" '+(note?.labels.includes(n)?'checked':'')+'>'+esc(label)+'</label>').join('')}</div>
        <label>依据或疑问<textarea id="fieldNote" rows="3" placeholder="哪句话让你这样判断？">${esc(note?.note||'')}</textarea></label>
        <p>只保存在观察记录中，AI 看不到。</p><div class="row actions">${button('saveNote','保存标注','primary')}</div>`)
      press('saveNote',()=>run(async()=>{
        const labels=[...document.querySelectorAll('.checkGrid input:checked')].map(el=>+el.value)
        await api('annotate',{id,index:i,labels,note:$('fieldNote').value,previous:note})
        $('dialog').close();await refresh()
      }))
    })
  }
  function showTests(){
    const rows=observations.filter(o=>suiteOf(o)===suite)
    const transfer=suite==='transfer',questions=transfer?S.transfer:S.questions
    const own=rows.filter(s=>s.branch===B.id)
    const choice=k=>rows.find(o=>o.id===k)
    const current=choice(right)||own[0]||rows[0]
    const prev=choice(left)||own[1]||rows.find(x=>x.id!==current?.id)
    left=prev?.id;right=current?.id
    $('studyBody').innerHTML=`<div class="card sheet">
      ${top('遗忘后的行为测试','每个问题独立读取同一份人格和当前记忆。回答、标注和快照不会进入后续对话。',row(button('cadence',S.study.interval?'每 '+S.study.interval+' 轮':'定期操作'),button('observeNow',transfer?'运行三问':'运行五问','primary')))}
      <div class="suiteTabs">${Object.entries(book).map(([key,label])=>`<button data-suite="${key}" aria-pressed="${suite===key}">${label}</button>`).join('')}
        <small>${transfer?'问题里没有“告别”二字。看它怎样写停服通知、安排最后一天和回复旧友。':'从初见问到重逢，比较它怎样回忆、推断和面对关系。'}</small></div>
      <div class="axes"><small>标注维度</small>${S.axes.map(a=>'<span>'+a+'</span>').join('')}</div>
      <div id="beforeAfter"></div></div>`
    press('cadence',cadence)
    document.querySelectorAll('[data-suite]').forEach(el=>el.onclick=()=>{
      suite=el.dataset.suite;left=right=null;showTests()
    })
    press('observeNow',()=>run(async()=>{
      const s=slotOf(B.slot)
      if(s.provider!=='local'&&!confirm('向 '+s.base+' 发送人格、记忆和 '+questions.length+' 个独立问题，可能计费。继续？'))return
      const result=await tracked('observe',{suite},questions.length)
      left=own[0]?.id||current?.id;right=result.ids[0]
      await refresh()
      notify('已保存'+book[suite]+'的独立回答。当前长期记忆未变。')
    },'正在独立运行'+book[suite]+'…'))
    if(!current){
      $('beforeAfter').innerHTML=`<p class="why">先留一份基线。抽象或遗忘后再测一次，看看哪些话变了。以下问题始终相同。</p>${questions.map((q,i)=>'<div class="question"><b>0'+(i+1)+'</b>'+esc(q)+'</div>').join('')}`
      return
    }
    const pair=prev&&prev.id!==current.id?[prev,current]:[current]
    const eq=pair.length===2&&JSON.stringify(prev.questions)===JSON.stringify(current.questions)
    const subtitle=eq?'相同问题下，有 '+current.answers.filter((v,i)=>v!==prev.answers[i]).length+' / '+questions.length+' 个回答的文字发生变化。'+(prev.model!==current.model||prev.persona!==current.persona?'模型或人格不同，请谨慎归因。':'请结合当时的记忆判断。'):'可以在下一次变更后再次测试。'
    const columns=pair.length===2?'compare':''
    $('beforeAfter').innerHTML=`<div class="${columns}">${pair.map((s,i)=>'<div><label>观察 '+(i?'B':pair.length===2?'A':'记录')+'<select id="'+(s===current?'viewRight':'viewLeft')+'">'+opts(rows,s.id,sampleTitle)+'</select></label>'+snapshotInfo(s)+'</div>').join('')}</div>
      <div class="why">${!own.length?'当前分支尚未测试。下方显示其他分支的记录。 ':''}${esc(subtitle)} 仅当前分支的回答可标注。</div>
      ${eq?'<details><summary>当时的记忆差异</summary>'+(diff(prev.memory,current.memory)||'记忆原文相同')+'</details>':''}
      ${current.questions.map((q,i)=>`<div class="question"><b>0${i+1}</b>${esc(q)}</div><div class="${columns}">${pair.map(s=>answer(s,i)).join('')}</div>`).join('')}
      <div class="row actions">${button('exportStudy','导出当前对照')}</div>`
    if($('viewLeft'))$('viewLeft').onchange=()=>{left=+$('viewLeft').value;if(left===right)right=prev.id;showTests()}
    $('viewRight').onchange=()=>{right=+$('viewRight').value;if(left===right)left=current.id;showTests()}
    press('exportStudy',()=>download('遗忘观察-'+B.name+'.txt',readingsText(pair)))
    markButtons()
  }
  const letter=n=>String.fromCharCode(65+n)
  const descriptions=['先保留事实，其余从早到晚淘汰。','先保留关系，其余从早到晚淘汰。','先放下最早写入的一条。','把保留、压缩与遗忘交给它。','等概率抽取，记录本次种子。']
  const markBranch=n=>`<span class="badge k${n}">${letter(n)}</span>`
  function showForks(){
    const rows=S.family
    const intro=top('人格分叉','同一个起点，五种取舍。可以走相同的路，也可以给它们不同的经历。',button('openGroup','新建五路分叉','primary'))
    const groups=(S.groups||[]).filter(g=>g.id!==S.study.groupId)
    const others=groups.length?'<label>转到其他实验组<select id="pickGroup"><option value="">选择实验组</option>'+opts(groups,null)+'</select></label>':''
    if(!rows.length){
      $('studyBody').innerHTML=`<div class="card sheet">${intro}<div class="strategies">${S.policies.map((name,i)=>`<div>${markBranch(i)}<h3>${name}</h3><p>${descriptions[i]}</p></div>`).join('')}</div>
      <p class="why">克隆当前人格与记忆，五份独立档案各有 ${B.cap} B。记忆不满时也能主动尝试「各忘一条」。</p>${others}</div>`
    }else{
      const aligned=rows.every(r=>r.turns===rows[0].turns)
      const title=aligned?'已对齐 · 各 '+rows[0].turns+' 轮':'轮数不齐 · 先进入较少的分支补齐对话'
      const busyManual=rows.some(r=>r.manual)
      const cards=rows.map(r=>`<article class="forkItem"><div class="row">${markBranch(r.policy)}<div><strong>${S.policies[r.policy]}</strong><small>${r.turns} 轮 · ${bytes(r.memory)} B${r.manual?' · 人工':''}</small></div>
        <span class="spacer"></span><button data-join="${r.id}" class="quiet">进入 ›</button></div>
        <p>${esc(descriptions[r.policy])}</p>
        <div class="forkAnswer">${esc(r.last||'尚未对话')}</div>
        <details><summary>当前记忆与决策</summary><div class="pre">${esc(r.memory||'（空白）')}</div><small>${esc(r.why||'继承起点，独立计轮。')}</small></details></article>`).join('')
      $('studyBody').innerHTML=`<div class="card sheet">${intro}<div class="row wrap groupActions">${button('groupSay','同步对话','primary')}${button('groupForget','各忘一条')}${button('groupCheck','五路行为测试')}<span class="spacer"></span><small>${title}</small></div>
      ${busyManual?'<p class="warning">有分支使用人工干预。同步对话或遗忘前，请切回自主取舍。</p>':''}
      <div class="forkGrid">${cards}</div><div id="matrix"></div>${others}</div>`
      document.querySelectorAll('[data-join]').forEach(el=>el.onclick=()=>run(async()=>{await refresh(+el.dataset.join);pageTab('home')}))
      press('groupSay',()=>groupDialog('groupChat'))
      press('groupForget',()=>groupDialog('groupLoss'))
      press('groupCheck',()=>groupDialog('groupObserve'))
      matrix()
    }
    press('openGroup',createGroup)
    if($('pickGroup'))$('pickGroup').onchange=()=>{const id=+$('pickGroup').value;if(id)run(()=>refresh(id))}
  }
  function createGroup(){
    modal('新建五路分叉',`<label>实验组名称<input id="groupName" maxlength="30" value="平行实验 ${S.branches.length+1}"></label>
      <p>从「${esc(B.name)}」当前状态出发，共享相同的初始人格、模型和 ${S.used} B 记忆。分支各自使用 ${B.cap} B 上限，自主取舍，继承衰减期限，定期操作默认关闭。</p>
      <div class="roster">${S.policies.map((name,i)=>row(markBranch(i),'<b>'+name+'</b>','<small>'+descriptions[i]+'</small>')).join('')}</div>
      <p>A、B、C、E 由模型提议新增笔记，超限时按条件淘汰整行。D 可以自主重写。先后按原条目写入顺序计算，同轮按行序。</p>
      <div class="row actions">${button('makeGroup','创建五个独立分支','primary')}</div>`)
    press('makeGroup',()=>run(async()=>{
      const result=await api('split',{name:$('groupName').value})
      $('dialog').close();await refresh(result.branch);go('forks')
    }))
  }
  function groupDialog(op){
    const chat=op==='groupChat',test=op==='groupObserve'
    const rows=S.family
    const targets=test||chat?rows:rows.filter(r=>r.policy===3)
    const destinations=[...new Set(targets.map(r=>service(slotOf(r.slot))))].join('、')
    const options=test?`<label>行为题组<select id="groupSuite"><option value="five">固定五问 · 共 25 次</option><option value="transfer">情境三问 · 共 15 次</option></select></label>`:''
    const desc=chat?'五个独立请求。另有已启用的定期操作和可能的超限重试。':test?'每个分支回答同一套问题，每题独立请求。仅保存快照。':'对每个分支尝试移除一条。D 需要 1 个请求，可拒绝遗忘。旧原文留在各自的档案馆。'
    const title=chat?'同步推进一轮':test?'五路行为测试':'各忘一条'
    modal(title,`${options}${chat?'<label>本轮经历<select id="storyMode"><option value="same">相同输入</option><option value="different">分别输入五段经历</option></select></label><div id="stories"></div>':''}
      <p>${desc} 任何一路失败，本组不会部分保存。发出的云端请求仍可能收费。</p>
      <div class="why">${esc(destinations)}</div><div class="row actions">${button('runGroup','确认'+title,'primary')}</div>`)
    if(chat){
      const drafts=Array(5).fill('')
      $('storyMode').onchange=()=>{
        document.querySelectorAll('#stories textarea').forEach((t,i)=>drafts[i]=t.value)
        const same=$('storyMode').value==='same'
        $('stories').innerHTML=rows.slice(0,same?1:5).map((r,i)=>`<label>${same?'对五个分支说':letter(i)+' · '+S.policies[i]}<textarea id="story${i}" rows="${same?4:2}" placeholder="这一次发生了什么？">${esc(drafts[i])}</textarea></label>`).join('')
      }
      $('storyMode').onchange()
    }
    press('runGroup',()=>run(async()=>{
      const texts=chat?rows.map((_,i)=>$('story'+($('storyMode').value==='same'?0:i)).value):undefined
      const payload={texts,revisions:rows.map(r=>r.rev),confirm:true}
      if(test)payload.suite=$('groupSuite').value
      const result=test||chat?await tracked(op,payload,test?(payload.suite==='transfer'?15:25):5):await api(op,payload)
      $('dialog').close();batch=null;await refresh()
      if(result.warning||result.scheduled?.length)showFeedback(result)
      else notify(test?'五路快照已保存。':chat?'五个分支都推进了一轮。':'五个分支的取舍已记录。')
    },test?'正在运行 25 个独立问题，请保持应用在前台…':'正在逐个处理，全部成功后一起保存…'))
  }
  function matrix(){
    const map=new Map()
    for(const o of observations)if(S.family.some(r=>r.id===o.branch)){
      if(!map.has(o.batch))map.set(o.batch,[])
      map.get(o.batch).push(o)
    }
    const groups=[...map.values()].filter(rows=>rows.length===5)
    if(!groups.length){$('matrix').innerHTML='<p class="why">运行「五路行为测试」后，可在这里逐题比较语言习惯、关系判断和价值选择。</p>';return}
    const rows=(map.get(batch)?.length===5?map.get(batch):groups[0]).sort((a,b)=>a.branch-b.branch)
    batch=rows[0].batch
    const selectedSuite=suiteOf(rows[0])
    if(topic>=rows[0].questions.length)topic=0
    const even=rows.every(o=>o.turns===rows[0].turns)
    $('matrix').innerHTML=`<div class="matrixHead"><h3>五路回答</h3><select id="batchPick" aria-label="选择对照批次">${opts(groups.map(g=>({id:g[0].batch,name:book[suiteOf(g[0])]+' · '+stamp(g[0].stamp)+' · #'+g[0].id})),batch)}</select>${button('exportBatch','导出五路对照')}</div>
       ${!even?'<small>本组轮数不一致。不同经历与轮数都可能影响结果。</small>':''}
       <div class="axes">${topics[selectedSuite].map((x,i)=>`<button data-topic="${i}" class="${topic===i?'on':''}">${i+1}. ${x}</button>`).join('')}</div>
       <h3>${esc(rows[0].questions[topic])}</h3>
       ${rows.map((o,i)=>`<div class="matrixRow"><div>${row(markBranch(i),'<b>'+S.policies[i]+'</b>','<small>'+o.turns+' 轮</small>')}${snapshotInfo(o)}</div>${answer(o,topic)}</div>`).join('')}`
    $('batchPick').onchange=()=>{batch=$('batchPick').value;matrix()}
    document.querySelectorAll('[data-topic]').forEach(el=>el.onclick=()=>{topic=+el.dataset.topic;matrix()})
    press('exportBatch',()=>download('五路对照-'+rows[0].id+'.txt',readingsText(rows)))
    markButtons()
  }
  function readingsText(rows){
    return ['遗忘后的行为测试',...rows.map(o=>[book[suiteOf(o)],sampleTitle(o),o.model,o.persona,'当时的记忆',o.memory||'（空白）',...o.questions.map((q,i)=>[q,o.answers[i],noteText(o.notes[i])].join('\n'))].join('\n'))].join('\n\n')
  }
  function archiveText(){
    return ['遗忘档案馆 · '+B.name,'包含旧原文，仅供实验者查看。',...archive.map(x=>['#'+x.event.id,stamp(x.event.stamp),x.event.model,x.event.action,S.types[x.kind],x.text,x.event.reason,...(x.next?['当时留下　'+x.next]:[])].join('\n'))].join('\n\n')
  }
  function report(){
    if(!S.study)return ''
    return ['记忆分类 · '+S.policies[S.study.policy],...notes.map(n=>S.types[n.kind]+' · '+stepName(n.depth)+' · '+n.n+' B　'+n.text),archiveText(),readingsText(observations.filter(o=>o.branch===B.id).reverse())].join('\n\n')
  }
  function forkButton(){
    $('origin').parentElement.insertAdjacentHTML('beforebegin',button('splitLink','人格分叉 · 同时创建五种取舍条件'))
    press('splitLink',createGroup)
  }
  press('study',()=>go(area));press('studyShortcut',()=>go('notes'))
  areaButtons().forEach(b=>b.onclick=()=>go(b.dataset.area))
  return {refreshStudy,showFeedback,report,forkButton}
})()
function studyRefresh(reset){researchView.refreshStudy(reset)}
function studyReport(){return researchView.report()}
function studyResult(x){researchView.showFeedback(x)}
function studyForkButton(){researchView.forkButton()}
