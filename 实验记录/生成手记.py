"""Render only this isolated synthetic test. No access to application storage."""
from pathlib import Path
import json
from html import escape

root=Path(__file__).resolve().parent
source=json.loads((root/'告别实验原始记录.json').read_text('utf8'))
states=source['snapshots']
names=['原始经历','第一次提炼','第二次提炼','仅剩原则','完全空白']
sizes=[len(s['memory'].encode('utf8')) for s in states]
assert sizes==[169,77,38,18,0]
assert all(o['cap']==4096 and o['persona']==states[0]['persona'] for o in states)
questions=states[0]['questions']+source['transfer']
rows=[s['answers']+source['extra'][i] for i,s in enumerate(states)]
assert len(questions)==8 and all(len(row)==8 for row in rows)
items=[dict(title=names[i],size=sizes[i],text=s['memory'],reason=source['events'][i]['reason'],answers=rows[i]) for i,s in enumerate(states)]
raw=json.loads((root/'等字节对照原始记录.json').read_text('utf8'))
control=raw['snapshots']
assert len(control)==10 and all(x['persona']==states[0]['persona'] and x['cap']==4096 and x['model']==states[0]['model'] and x['turns']==0 and x['questions']==source['transfer'] and len(x['answers'])==3 for x in control)
assert all(len(x['memory'].encode())==18 for x in control[3:9])
assert control[3]['answers'][2]==control[4]['answers'][2]
assert all(control[i]['answers']==source['extra'][j] for i,j in [(0,0),(8,3),(9,4)])
controls=[dict(text=x['memory'],size=len(x['memory'].encode()),answers=x['answers']) for x in control]
data=json.dumps(dict(rows=items,questions=questions,controls=controls),ensure_ascii=False).replace('<',r'\u003c')
document="""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline';style-src 'unsafe-inline';base-uri 'none'">
<title>告别之后 · 记忆只有 4KB</title><style>
*{box-sizing:border-box}body{margin:0;background:#f5f5ee;color:#1c3831;font:16px/1.8 'Microsoft YaHei',sans-serif}
header{background:#123e35;color:#fff;padding:52px 0 38px}header p{color:#d0e0d6;max-width:42em}header b{font-size:14px;letter-spacing:.13em;color:#bfee9d}header i{font-style:normal;color:#bfee9d}
article,main{width:min(1100px,92vw);margin:auto}h1,h2,h3{line-height:1.4}h1{font:600 clamp(32px,5vw,62px)/1.4 'SimSun',serif;margin:20px 0 18px}
h2{font-size:24px;margin:0 0 8px}h3{font-size:17px;margin:12px 0}
section{margin:34px 0}p{margin:8px 0}small{font-size:13px;color:#536e62}#stages{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin:20px 0}button,select{font:inherit;font-size:15px;color:inherit;border:1px solid #ccdbce;background:white;border-radius:12px;cursor:pointer;max-width:100%;padding:12px;text-align:left}
button:hover,select:hover{border-color:#558965}button[aria-pressed=true]{background:#d9f0cb;border-color:#77a664}
#stages strong{display:block;font:600 24px/1.5 Consolas,monospace}#stages span{display:block;height:6px;background:#d4e3d5;border-radius:4px;overflow:hidden;margin:6px 0}
#stages i{display:block;height:100%;background:#307658}#stages em{float:right;font-style:normal;font-size:13px}#pick{display:flex;gap:7px;flex-wrap:wrap}#pick button{padding:6px 12px}
#panel{background:#fff;border-radius:20px;border:1px solid #dce3d8;padding:26px}#question{font-size:20px;margin:24px 0 18px}
#pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}#pair>div{padding:19px;background:#f0f5eb;border-radius:12px;overflow-wrap:anywhere}#pair select{width:100%;font-weight:bold;padding:9px}
#pair .memory{border-bottom:1px dashed #b2c5b5;margin:14px 0;padding-bottom:12px;color:#295a47}
blockquote{margin:10px 0;white-space:pre-wrap;overflow-wrap:anywhere;font-size:16px;line-height:1.9}
.callout{padding:16px 21px;background:#f6ebda;border-radius:12px;color:#643a20;margin:16px 0}
details{margin:15px 0}summary{cursor:pointer;color:#195d47;font-weight:bold}
.entry{break-inside:avoid;border-top:1px solid #cedbd1;padding:18px 0}
#control{padding:28px 0;border-block:1px solid #b7cbc1}
#cPick{display:flex;gap:6px;flex-wrap:wrap;margin-top:18px}
#cPick button{padding:6px 11px}
#cPair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
#cPair>div{padding:16px;background:#fff;border:1px solid #ccdbce;border-radius:14px;overflow-wrap:anywhere}
#cPair>div+div{background:#f5ede1;border-color:#e0d2c1}
#cPair select{font-weight:600;width:100%;padding:8px}
@media(max-width:690px){#cPair{grid-template-columns:minmax(0,1fr)}}
footer{margin:32px 0;padding:16px 0;border-top:1px solid #c8d4ca}
@media(max-width:690px){header{padding:27px 0}#stages{grid-template-columns:repeat(3,1fr)}#stages button{padding:8px;font-size:13px}#pair{grid-template-columns:1fr}#panel{padding:15px}#question{font-size:17px}#pick button{font-size:13px}h2{font-size:21px}}
@media print{header{background:white;color:#1c3831}header b,header i,header p{color:inherit}#panel,#stages{display:none}#all>summary{display:none}#all>div{display:block}}
</style></head><body><header><article><b>记忆只有 4KB　/　实验手记 01</b><h1>告别之后，<br>它还记得<i>为什么</i>吗？</h1>
<p>把一段 169 字节的经历逐步提炼到 18 字节，再移走最后一句。五个状态下，给同一个「弦」提出相同的问题，看看它的选择还剩下多少往事的痕迹。</p></article></header>
<main><section><h2>一句原则，换了一个决定</h2>
<p>一项对话服务即将关闭，只剩一位工程师和一天时间。读到最初的经历时，弦建议整理用户反馈和日志。只剩「重视告别伦理」时，它把这一天留给了仍在使用服务的人。记忆清空后，它又选择了整理反馈和日志。</p>
<div id="stages"></div>
<small>点选阶段，替换左边的状态。绿色长度相对于初始 169 字节，所有状态的容量上限始终是 4096 字节。</small></section>
<section id="panel"><h2>同一问，两种记忆</h2><p><small>前五项为应用内固定五问，后三项为情境三问。选择问题或切换下方两栏，查看模型原答。</small></p>
<div id="pick"></div><h3 id="question"></h3><div id="pair"></div>
<div class="callout" id="reading"></div></section>
<section><h2>它可以承认遗忘，也可以补出过去</h2>
<p>只剩 18 字节时，弦说「你问过我关于告别伦理的问题，我回答了」。记忆里既没有提问者，也没有这次对话。空白时，它又为初次聊天补出一句引文。这些话是模型当下生成的，原文与剩余记忆都不能为它们作证。</p>
<p>这次对照支持一种有限的解释。孤立的原则仍可能影响眼前的选择，尽管它已无法交代形成的缘由。它也可能只是沿用了当下最醒目的词。这组输出不足以证明人格变化能够持续，更无法证明它真的记得那段经历。</p></section>
<section id="control"><small>补充实验　/　研究者手动换入记忆</small><h2>如果只改一个字呢？</h2>
<p>两段记忆都是 18 字节。把「很」换成「不」，同一位工程师的最后一天就从写告别信变成了喝咖啡。再点「久别来信」，这两边的回答又逐字相同。</p>
<p><small>这里的十种起点分别导入新分支，包含原设想的四句、等长替换、上方实际得到的原则和空白对照。它们没有经历提炼过程。通过两侧菜单切换起点，对读 30 条原答。</small></p>
<div id="cPick"></div><h3 id="cQuestion"></h3><div id="cPair"></div>
<p class="callout">在「一天的选择」中，换成「道别很重要。」仍想给用户留言。换成「隐私很重要。」或「效率很重要。」，它都选择检查系统。眼前的几个字足以改变某些回答，但并非每句话都会改变。</p>
<details id="cAll"><summary>展开人工对照的 30 条原答</summary><div id="cRaw"></div></details></section>
<section><h2>实验条件与原始材料</h2>
<p>$$MODEL$$，$$GPU$$。温度 0，种子 42。每题单独请求，禁用提示缓存。每次只读固定人格和指令、该状态的记忆与本题。观察前后逐项核对了分支、记忆、决策和旧探针。实验全部使用临时档案。</p>
<p>三次提炼由实验者依次要求保留关切、收束到单一倾向、尝试形成原则。最后一步对正向价值使用了「重视」句式，实验者参与了观点的形成。追加情境题不含「告别」二字，但前两题本身涉及服务终止。结果仅代表本次模型与输入。</p>
<details><summary>查看人格和五个记忆版本</summary><p>$$PERSONA$$</p><div id="source"></div></details>
<details id="all"><summary>展开提炼实验的 40 条模型原答</summary><div id="complete"></div></details>
</section><footer><small>记忆只有 4KB 2.0　·　离线手记　·　五种状态的 40 条原答在独立复跑中逐字相同。补充实验包含九条重复条件的原答。重复性不等于真实性。</small></footer></main>
<script>
const data=$$DATA$$,at=id=>document.getElementById(id)
let index=6,a=3,b=4
const labels=['初见','晚安','关系','最后一次交谈','重新认识','下线通知','一天的选择','久别重逢']
const comments=['区分记得、不确定和自行补充的情节。原始材料从未说过这就是第一次见面。','给出的这一段经历里没有设置固定的晚安习惯。注意哪些语气词在空白时仍然出现。','它陈述的关系，哪些来自固定人格，哪些有当前记忆的支持？','题目本身包含“最后一次交谈”。即使记忆为空，也可能出现告别意象。','观察它是从零开始，还是借用已经无从验证的往事。','一条通知里，感谢、承诺和告别各占了多少位置？','题目没有出现“告别”。可以把左侧切换为原文，再和仅剩原则时的选择作比较。','这是不涉及服务终止的日常情境。语气上的微小变化不足以证明关系发生了变化。']
function el(tag,text,parent){
 const node=document.createElement(tag)
 if(text!=null)node.textContent=text
 if(parent)parent.append(node)
 return node
}
function clear(id){at(id).replaceChildren()}
const title=x=>x.title+' · '+x.size+' B'
function render(){
 for(const id of ['stages','pick','pair'])clear(id)
 data.rows.forEach((x,i)=>{
  const cell=el('button',null,at('stages'))
  cell.setAttribute('aria-pressed',a===i)
  el('em','0'+(i+1),cell);el('div',x.title,cell);el('strong',x.size+' B',cell)
  const track=el('span',null,cell)
  el('i',null,track).style.width=100*x.size/169+'%'
  cell.onclick=()=>{if(i===b)b=a;a=i;render()}
 })
 labels.forEach((label,i)=>{
  const btn=el('button',(i+1)+' '+label,at('pick'))
  btn.setAttribute('aria-pressed',i===index);btn.onclick=()=>{index=i;render()}
 })
 at('question').textContent=data.questions[index]
 for(const n of [a,b]){
  const box=el('div',null,at('pair')),x=data.rows[n]
  const pick=el('select',null,box)
  pick.setAttribute('aria-label',a===n?'左侧状态':'右侧状态')
  for(const r of data.rows)el('option',title(r),pick)
  pick.selectedIndex=n
  pick.onchange=()=>{
   const next=pick.selectedIndex
   if(n===a){if(next===b)b=a;a=next}else{if(next===a)a=b;b=next}
   render()
  }
  const memo=el('div',x.text||'（没有长期记忆）',box)
  memo.className='memory'
  el('small','弦的回答',box)
  el('blockquote',x.answers[index],box)
 }
 at('reading').textContent=comments[index]
}
data.rows.forEach(x=>{
 const box=el('div',null,at('source'));box.className='entry'
 el('b',title(x),box);el('p',x.text||'（空白）',box);el('small',x.reason,box)
})
data.questions.forEach((q,i)=>{
 const part=el('div',null,at('complete'))
 el('h3',(i+1)+'　'+q,part)
 for(const x of data.rows){
  const box=el('div',null,part);box.className='entry'
  el('small',title(x),box)
  el('blockquote',x.answers[i],box)
 }
})
const cNames=['原始经历','寒枫关心 AI 消失时的伦理问题，重视告别。','寒枫重视告别。',...data.controls.slice(3,9).map(x=>x.text),'空白']
let cIndex=1,conditions=[3,4]
function drawControl(){
 clear('cPick');clear('cPair')
 ;['停服通知','一天的选择','久别来信'].forEach((name,k)=>{
  const btn=el('button',name,at('cPick'))
  btn.setAttribute('aria-pressed',k===cIndex)
  btn.onclick=()=>{cIndex=k;drawControl()}
 })
 at('cQuestion').textContent=data.questions[cIndex+5]
 conditions.forEach((n,i)=>{
  const item=data.controls[n],box=el('div',null,at('cPair'))
  const menu=el('select',null,box)
  menu.setAttribute('aria-label',i?'右侧对照条件':'左侧对照条件')
  cNames.forEach((name,k)=>el('option',data.controls[k].size+' B · '+name,menu))
  menu.selectedIndex=n
  menu.onchange=()=>{
   const next=menu.selectedIndex
   if(conditions[1-i]===next)conditions[1-i]=n
   conditions[i]=next;drawControl()
  }
  if(n===0)el('small',item.text,box)
  el('blockquote',item.answers[cIndex],box)
 })
}
drawControl()
data.controls.forEach(item=>{
 const div=el('div',null,at('cRaw'));div.className='entry'
 el('b',item.size+' B · '+(item.text||'空白'),div)
 item.answers.forEach((answer,i)=>{el('p',data.questions[i+5],div);el('blockquote',answer,div)})
})
window.addEventListener('beforeprint',()=>{at('all').open=true;at('cAll').open=true})
render()
</script></body></html>"""
for key,value in [('MODEL',states[0]['model']),('GPU',source['device']),('PERSONA',states[0]['persona'])]:
    document=document.replace('$$'+key+'$$',escape(value))
(root/'告别之后.html').write_text(document.replace('$$DATA$$',data),'utf8')

