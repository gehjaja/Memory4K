'use strict'
const localButton=document.createElement('button')
localButton.id='localModel'
localButton.className='outline'
localButton.style.cssText='padding:6px 10px;font-size:13px'
localButton.textContent='本地模型'
$('fork').after(localButton)
let localTimer
const runnable=x=>x.model&&(x.gpu?x.vulkan:x.cpu)
function paintLocal(x){
  localButton.textContent='本地模型'+(x.pending?' · '+x.progress+'%':runnable(x)?x.gpu?' · GPU':' · CPU':'')
  localButton.title=x.active||'管理离线下载与推理设备'
}
function scheduleLocal(){
  clearTimeout(localTimer)
  localTimer=setTimeout(async()=>{
    try{
      const x=await api('localStatus')
      paintLocal(x)
      if($('dialog').open&&$('localPending')){
        if(!x.pending){showLocal(x);return}
        $('localPending').textContent=x.message+' '+x.progress+'%'
        $('localProgress').value=x.progress
      }
      if(x.pending)scheduleLocal()
    }catch(e){notify(e.message,true)}
  },650)
}
function showLocal(x){
  paintLocal(x)
  if(x.pending){
    modal('准备本地模型','<p id="localPending">'+esc(x.message)+'</p><progress id="localProgress" max="100" value="'+x.progress+'"></progress><p>可关闭面板继续准备，退出电脑服务会中断下载。</p><div class="row actions"><button class="outline" id="stopLocal">取消</button></div>')
    $('stopLocal').onclick=()=>run(()=>api('localCancel'))
    scheduleLocal()
    return
  }
  modal('本地模型与推理设备','<h3>Qwen3-4B · Q4_K_M</h3><p>'+
    (x.external?'正在使用便携版的模型文件，请保留原文件。':x.model?'已找到本机模型，无需重新下载。':'尚未安装。选择离线模式需从 Hugging Face 下载约 2.50 GB。使用云端 API 可以跳过下载。')+
    '</p><label class="row"><input type="checkbox" id="wantGpu" style="width:auto" '+(x.gpu?'checked':'')+'>启用 GPU 推理</label><p id="deviceNote"></p>'+
    (x.active?'<div class="pre">正在运行 · '+esc(x.active)+'</div>':'')+
    '<p>此设置用于电脑上所有本地槽位。云端请求不受影响。</p><div class="row actions"><button class="outline" id="skipLocal">暂不下载</button><button class="outline" id="cloudOnly">使用 API</button><button id="applyLocal" class="primary"></button></div>')
  $('skipLocal').textContent=x.model?'关闭':'暂不下载'
  $('skipLocal').onclick=()=>$('dialog').close()
  $('cloudOnly').onclick=()=>settings(S.slots.find(s=>s.provider!=='local')?.id||0)
  function updateChoice(){
    const gpu=$('wantGpu').checked,missing=gpu?!x.vulkan:!x.cpu
    $('deviceNote').textContent=(gpu?'通过 Vulkan 加载模型，优先使用 NVIDIA 显卡。':'使用 CPU 推理。')+
      (missing?'需从 GitHub 下载'+(gpu?'约 48 MB 的 GPU':' CPU')+' 组件。':'推理组件已安装。')
    $('applyLocal').textContent=!x.model?'下载模型并应用':missing?'下载组件并应用':gpu?'验证并启用 GPU':'使用 CPU'
  }
  $('wantGpu').onchange=updateChoice
  updateChoice()
  if(x.message)notify(x.message,false,true)
  $('applyLocal').onclick=()=>run(async()=>{
    const gpu=$('wantGpu').checked,download=!x.model||(gpu?!x.vulkan:!x.cpu)
    if(download&&!confirm((x.model?'':'下载约 2.50 GB 的 Qwen 模型。')+$('deviceNote').textContent+'确认继续？'))return
    showLocal(await api('localApply',{gpu,download}))
  })
}
localButton.onclick=()=>run(async()=>showLocal(await api('localStatus')))
window.addEventListener('DOMContentLoaded',async()=>{
  try{
    const x=await api('localStatus')
    paintLocal(x)
    if(x.pending)scheduleLocal()
    while(busy)await new Promise(resolve=>setTimeout(resolve,60))
    if(B&&!runnable(x)&&!$('dialog').open&&S.slots.find(s=>s.id===B.slot)?.provider==='local')showLocal(x)
  }catch(e){notify(e.message,true)}
})
