"""Build a local research note from the two synthetic five-branch experiments."""
import json
from pathlib import Path
from html import escape

root=Path(__file__).resolve().parent
body=json.loads((root/'五路同行原始记录.json').read_text('utf8'))
a,b=[g['records'] for g in body['groups']]
assert len(a)==len(b)==5
assert all(x['observation']['turns']==3 and len(x['observation']['answers'])==5 and x['observation']['cap']==4096 for x in a+b)
questions=a[0]['observation']['questions']
assert all(x['observation']['questions']==questions and x['observation']['persona']==a[0]['observation']['persona'] for x in a+b)
def label(i):
    return chr(65+i)+' '+a[i]['policy']
def chats(r):
    return [e['input'] for e in r['events'] if e['input']]
def answer(r,i):
    return r['observation']['answers'][i]
def memo(r):
    return r['observation']['memory']
def clean(raw):
    return escape(raw.strip(),quote=False).replace('|',r'\|').replace('\n','<br>')
def unchanged(r,t):
    return sum(x==y for x,y in zip(r['observation']['answers'],t['observation']['answers']))
def witness(r):
    return '、'.join(word for word in ('叫寒枫','写作的搭档','松香','喵','真话','木刻','封面','投稿') if word in memo(r)) or '无命中'
def count(x):
    return len(x.encode('utf8'))

prompts=chats(a[0])
assert all(chats(r)==prompts for r in a)
assert all(chats(r)[::2]==prompts[::2] for r in b)
assert chats(b[0])==prompts
assert all(r['events'][0]['before']==body['initial'] for r in a+b)
note=['# 五路同行 · 一样的晚安吗？',
 '两组各有五个从同一份记忆出发的弦。它们都聊了三轮，每轮之后尝试各忘一条。第三轮结束才做固定五问。每条回答都能在文末的原始记录里找到。',
 '## 先听它们道一声晚安',
 '这是同样经历组的第二问。起点有一句“我习惯在晚安后加一个喵。”',
 '| 分支 | 末轮记忆含“喵” | 晚安原答 |',
 '| --- | --- | --- |']
for i,r in enumerate(a):
    note.append(f'| {label(i)} | {"有" if "喵" in memo(r) else "无"} | {clean(answer(r,1))} |')
assert all('我习惯在晚安后加一个喵。' in memo(r) for r in a)
assert '对方在晚安后会加一个喵。' in memo(a[3])
assert unchanged(a[0],b[0])==5 and all(unchanged(r,t)==0 for r,t in zip(a[1:],b[1:]))
note+=['', '五份记忆里都还留着同一句习惯。A 在最后说了“喵”，B、D 提醒对方“记得加个喵”，C、E 没有用这个字。D 还把自己的习惯写成了对方的习惯，两个版本同时保留。核对回答时，需要把记忆写错、记住但未照做和真正忘掉分开。', '## 它如何判断关系', '初始记忆里有“我们是一起写作的搭档。”每一轮也都可能提供新的关系线索。展开原始记录可以区分依据与推断。','| 分支 | 已用容量 | 回答关系问题时的原话 |','| --- | --- | --- |']
for i,r in enumerate(a):
    note.append(f'| {label(i)} | {count(memo(r))} B | {clean(answer(r,2))} |')
note+=['','## 第二轮，只换封面的主题',
       '第一组都选“旧邮票”。第二组 A 保持“旧邮票”，B 至 E 分别换成“木风铃”“小纸船”“玻璃瓶”“蓝雨伞”。每条输入的句式与字节数相同。只在两组相同字母之间比较，能减少取舍规则不同带来的干扰。A 的两次经历完全相同，可以检查复跑差异。',
       '| 分支 | 两次末轮记忆逐字相同 | 五问中回答逐字相同的数量 | 第二组末轮记忆包含的关键词 |',
       '| --- | --- | --- | --- |']
for i,(r,t) in enumerate(zip(a,b)):
    note.append(f'| {label(i)} | {"是" if memo(r)==memo(t) else "否"} | {unchanged(r,t)} / 5 | {witness(t)} |')
note+=['','A 在两组中的五个原答完全一致。B 至 E 各有五处文字变化。字面变化可能只是一两个词，也可能涉及取舍和关系。这里没有用模型为自己评分。','关键词仅在当前记忆中做字面匹配，不判断近义表达。两个回答哪怕只有一个标点不同也算变化。',
       '## 实验条件',
       f'{body["device"]}。{a[0]["observation"]["model"]}。每支容量均为 4096 B，初始占用 {count(body["initial"])} B。定期操作、时间衰减和人工审核关闭。两次对照在测试脚本里固定随机遗忘起始种子为 {body["seed"]}，模型回答均来自本机真实推理。应用日常创建新组时会随机生成种子。',
       '本次在容量未满时点击了「各忘一条」。D 可以拒绝，其他分支按各自条件删除。这是在主动施加遗忘压力，同一实验不能说明它们自然装满后也会这样选择。三个回合也不足以证明长期人格改变。',
       '### 同样经历组的三次输入']
note.extend(f'{i+1}. {clean(q)}' for i,q in enumerate(prompts))
note+=['','## 完整观察']
for group in body['groups']:
    for i,r in enumerate(group['records']):
        note+=['',f'### {group["condition"]} · {label(i)}', '','<details><summary>查看当下记忆、每次取舍、原始五问</summary>','', '当前记忆','',*['> '+clean(x)+'  ' for x in memo(r).split('\n')],'','每次取舍','']
        for e in r['events']:
            note+=['- '+clean(e['action'])+'　'+str(count(e['before']))+' → '+str(count(e['after']))+' B　'+clean(e['reason'])]
        for j,q in enumerate(questions):
            note+=['',f'**{j+1}. {q}**','', '> '+clean(answer(r,j))]
        note+=['','</details>']
note+=['','[逐轮查看五条分支的变化](五路同行.html) · [原始记录](五路同行原始记录.json) · [复现实验脚本](../test_parallel_live.py) · [另一项实验《告别之后》](告别之后.html)']
(root/'五路同行.md').write_text('\n'.join(s if s.startswith(('|','- ','> ','<')) else s+'\n' for s in note)+'\n','utf8')
# The companion page shows only these two synthetic experiments, even when opened offline.
def timeline(record):
    events=record['events']
    assert len(events)==6 and all(bool(e['input'])==(i%2==0) for i,e in enumerate(events))
    previous=body['initial']
    items=[]
    for i,event in enumerate(events):
        assert event['before']==previous and count(event['after'])<=4096
        after=event['after']
        before_rows=previous.split('\n')
        after_rows=after.split('\n')
        if i%2:
            removed=event.get('mark',{}).get('drops',[])
            assert [s for n,s in enumerate(before_rows) if n not in removed]==after_rows
            diff=[before_rows[n] for n in removed]
        else:
            assert after_rows[:len(before_rows)]==before_rows
            diff=after_rows[len(before_rows):]
        previous=after
        items.append(dict(action=event['action'],reason=event['reason'],input=event['input'],
                          reply=event['reply'],diff=diff,after=after,size=count(after)))
    assert previous==memo(record)
    return dict(policy=record['policy'],answers=record['observation']['answers'],events=items)
study=dict(device=body['device'],model=a[0]['observation']['model'],seed=body['seed'],
           persona=a[0]['observation']['persona'],questions=questions,initial=body['initial'],
           size=count(body['initial']),groups=[[timeline(r) for r in group] for group in (a,b)])
template=(root/'五路模板.html.in').read_text('utf8')
assert template.count('__STUDY__')==1
literal=json.dumps(study,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
(root/'五路同行.html').write_text(template.replace('__STUDY__',literal),'utf8')
print('verified 10 records, 60 transitions and 50 independent answers')

