'use strict'
// Transfers are explicit and human-reviewed. Never serialize the branch or UI state wholesale.
function openTransfer(){
  if(!B||busy)return
  if(typeof phoneCall==='function')phoneLan()
  else desktopLan()
}
$('quickLan').onclick=openTransfer
function transferButtons(){
  $('content').querySelector('.actions').insertAdjacentHTML('beforebegin','<div class="row wrap"><button id="memoryOut" class="outline">导出当前记忆</button><button id="memoryIn" class="outline">导入记忆文件</button><button id="lan" class="outline">局域网直传</button></div>')
  $('lan').onclick=openTransfer
  $('memoryOut').onclick=()=>{
    modal('导出当前记忆','<p>仅导出当前分支的人格、容量和记忆。文件为明文，含个人内容，请只传给自己的设备。不会导出 API 配置、历史对话或审计记录。</p><div class="pre">'+esc(B.memory||'（空记忆）')+'</div><div class="actions row"><button class="primary" id="confirmMemoryOut">保存文件</button></div>')
    $('confirmMemoryOut').onclick=()=>{
      const text=JSON.stringify({format:'memory4k-1',persona:B.persona,cap:B.cap,memory:B.memory},null,2)
      const name=B.name+'-记忆.m4k.txt'
      if(typeof phoneCall==='function'){
        run(async()=>{await phoneCall('export',{name,text});$('dialog').close();notify('记忆文件已保存')},'请选择文件保存位置…')
      }else{
        const a=document.createElement('a')
        a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}))
        a.download=name;a.click()
        setTimeout(()=>URL.revokeObjectURL(a.href),5000)
        $('dialog').close()
      }
    }
  }
  $('memoryIn').onclick=()=>{
    if(typeof phoneCall==='function'){
      run(async()=>{showMemoryImport((await phoneCall('readMemory',{})).text)})
    }else{
      const file=document.createElement('input')
      file.type='file';file.accept='.txt,.json'
      file.onchange=()=>run(async()=>{
        if(!file.files.length)return
        if(file.files[0].size>128000)throw Error('记忆文件过大')
        showMemoryImport(await file.files[0].text())
      })
      file.click()
    }
  }
}
function showMemoryImport(raw,via='file'){
  let record
  try{record=JSON.parse(raw.replace(/^\uFEFF/,''))}catch{throw Error('请选择由本应用导出的 .m4k.txt 记忆文件')}
  if(record?.format!=='memory4k-1'||Object.keys(record).length!==4||![1024,4096,16384].includes(record.cap)||
      typeof record.persona!=='string'||!record.persona.trim()||bytes(record.persona)>2048||
      typeof record.memory!=='string'||bytes(record.memory)>record.cap)throw Error('记忆文件格式或字节长度不符合要求')
  const {format,persona,cap,memory}=record
  const slot=S.slots.find(x=>x.id===B.slot)
  modal('确认导入记忆','<p>导入会创建独立分支，沿用本机当前槽位和干预模式。时间衰减默认关闭。请核对人格和记忆，后续调用将发送至 '+esc(slot.provider==='local'?'本机离线模型':slot.base)+'。</p><label>新分支名称<input id="portableName" maxlength="40" placeholder="填写名称"></label><h3>初始人格</h3><div class="pre">'+esc(persona)+'</div><h3>记忆　'+bytes(memory)+' / '+cap+' B</h3><div class="pre">'+esc(memory||'（空记忆）')+'</div><div class="actions row"><button id="confirmMemoryIn" class="primary">创建独立分支</button></div>')
  $('portableName').value='导入分支 '+(S.branches.length+1)
  $('confirmMemoryIn').onclick=()=>run(async()=>{
    const result=await api('portable',{format,persona,cap,memory,via,name:$('portableName').value})
    await refresh(result.branch)
    $('dialog').close()
    pageTab(typeof phoneCall==='function'?'memNav':'home')
    notify('已导入，原分支保持不变')
  })
}

let activeLink,linkTimer
async function closeLink(){
  clearTimeout(linkTimer)
  const id=activeLink
  activeLink=null
  if(id)try{await api('lanClose',{id})}catch{}
}
$('dialog').addEventListener('close',closeLink)
window.addEventListener('pagehide',()=>{
  if(!activeLink||typeof session==='undefined')return
  clearTimeout(linkTimer)
  const id=activeLink
  activeLink=null
  fetch('/api/lanClose',{method:'POST',headers:{'Content-Type':'application/json','X-Session':session},body:JSON.stringify({id}),keepalive:true}).catch(()=>{})
})
function desktopLan(){
  run(async()=>{
    const config=await api('lanOptions')
    const ips=config.ips.map(ip=>({id:ip,name:ip}))
    modal('局域网直传','<p>两台设备接入同一个可信 Wi-Fi。仅开启你选择的单次传输，扫码有效期 3 分钟。请不要分享二维码或配对串。</p>'+
      '<label>电脑的 Wi-Fi 或有线地址<select id="lanIp">'+opts(ips,ips[0]?.id)+'</select></label>'+
      (ips.length?'<label>传输内容<select id="direction">'+(config.apk?'<option value="apk">首次安装 · 下载 Android 安装包</option>':'')+'<option value="send">电脑 → 手机 · 当前人格与记忆</option><option value="receive">手机 → 电脑 · 接收为新分支</option>'+(config.model?'<option value="model">电脑 → 手机 · 离线模型 2.50 GB</option>':'')+'</select></label><div class="pre" id="lanExplain"></div><div class="actions row"><button class="primary" id="enableLan">生成一次性二维码</button></div>':'<p>未找到可用的 IPv4 私网地址。请连接路由器或使用文件传档。</p>'))
    if(!ips.length)return
    $('direction').onchange=()=>$('lanExplain').textContent=({apk:'只提供已签名的 APK，不含档案和模型。浏览器下载使用明文 HTTP，请使用可信家庭网络并对照电脑核验 SHA-256。也可用数据线复制安装包。',send:'发送「'+B.name+'」的人格、容量和 '+S.used+' B 的记忆。不会发送密钥、日志、分支名。',receive:'手机确认发送后可在电脑预览，只有你确认才会新建分支。',model:'仅传输本机 qwen3.gguf，手机会核验文件。请保留至少 2.6 GB 空间。'})[$('direction').value]
    $('direction').onchange()
    $('enableLan').onclick=()=>run(async()=>{
      const ip=$('lanIp').value,mode=$('direction').value
      const res=await api('lanStart',{ip,mode})
      activeLink=res.id
      modal(({apk:'安装 Android 手机版',send:'发送记忆到手机',receive:'从手机接收记忆',model:'发送离线模型'})[mode],
        (mode==='apk'?'<p>手机用系统相机扫码，在浏览器中点击「下载安装包」。下载期间请保持此窗口打开。</p>':'<p>手机应用点「局域网 → 扫描二维码」。传输期间请保持此窗口打开。</p>')+
        '<canvas id="pairQr" style="display:block;width: min(100%,320px);height:auto;margin:auto;image-rendering:pixelated"></canvas>'+
        '<p style="text-align:center">'+esc(ip)+' · 端口 '+res.port+'</p><div id="lanState" class="pre">等待手机连接…</div>'+
        (mode==='apk'?'<div class="pre">安装包 SHA-256<br><small style="user-select:all">'+esc(res.digest)+'</small></div>':'')+
        '<details><summary>无法扫码时查看'+(mode==='apk'?'下载地址':'配对串')+'</summary><div class="pre" id="pairCode" style="user-select:all">'+esc(res.code)+'</div></details>'+
        '<p>超时请检查是否选对网卡、是否开启访客网络隔离，以及防火墙是否允许该程序访问专用网络。</p><div class="actions row"><button class="outline" id="cancelLan">结束传输</button></div>')
      const canvas=$('pairQr'),n=res.qr.length,ctx=canvas.getContext('2d')
      canvas.width=canvas.height=n*8
      ctx.fillStyle='#fff';ctx.fillRect(0,0,n*8,n*8)
      ctx.fillStyle='#142f27'
      res.qr.forEach((row,y)=>row.forEach((v,x)=>{if(v)ctx.fillRect(8*x,8*y,8,8)}))
      $('cancelLan').onclick=()=>$('dialog').close()
      const poll=async()=>{
        if(activeLink!==res.id||!$('dialog').open)return
        try{
          const r=await api('lanStatus',{id:res.id})
          if(activeLink!==res.id||!$('lanState'))return
          if(r.status==='done'){
            await closeLink()
            if(!$('dialog').open)return
            if(r.payload)showMemoryImport(JSON.stringify(r.payload),'lan')
            else if(mode==='apk')modal('安装包已发送','<p>下载入口已关闭。请核验手机上的文件，再打开安装。完成后可重新点击「局域网」发送离线模型或记忆。</p><div class="pre">安装包 SHA-256<br><small>'+esc(res.digest)+'</small></div>')
            else modal('传输完成','<p>电脑已发送完毕，局域网入口已关闭。'+(mode==='model'?'请等待手机完成文件校验。':'在手机上确认导入后才会保存。')+'</p>')
            return
          }
          if(!['waiting','working'].includes(r.status)){
            $('lanState').textContent=r.status==='expired'?'二维码已过期，请关闭后重新生成。':'传输未完成，请重新配对。'
            await closeLink();return
          }
          $('lanState').textContent=r.status==='waiting'?'二维码剩余 '+r.seconds+' 秒':'正在传输'+(mode==='model'?' · '+r.progress+'%':'…')
          linkTimer=setTimeout(poll,900)
        }catch(e){if(activeLink===res.id){notify(e.message,true);await closeLink()}}
      }
      linkTimer=setTimeout(poll,350)
    })
  })
}

