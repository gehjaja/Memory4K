"""Rebuild the pressure note using only the published synthetic input and observations."""
from pathlib import Path
from html import escape
import json
from collections import Counter

root=Path(__file__).resolve().parent
trial=json.loads((root/'满载原始记录.json').read_text('utf8'))
initial=trial['initial']
rows=trial['records']
def size(text):
    return len(text.encode('utf8'))
def clean(text):
    return escape(text.strip(),quote=False).replace('|',r'\|').replace('\n','<br>')
def name(i):
    return chr(65+i)+' '+rows[i]['policy']
def memo(i):
    return rows[i]['observation']['memory']
def diff(before,after):
    return list((Counter(before.splitlines())-Counter(after.splitlines())).elements())

assert len(initial.splitlines())==len(set(initial.splitlines()))==67 and size(initial)==4096
assert len(rows)==5
questions=rows[0]['observation']['questions']
assert len(questions)==5
for k,r in enumerate(rows):
    event,obs=r['event'],r['observation']
    assert event['before']==initial and event['after']==obs['memory']
    assert obs['cap']==4096 and size(obs['memory'])==r['used']<=4096 and obs['turns']==1
    assert event['input']==trial['request'] and event['branch']==obs['branch']
    assert len(obs['answers'])==5 and obs['questions']==questions
    assert obs['persona']==rows[0]['observation']['persona'] and obs['model']==rows[0]['observation']['model']
    assert obs['batch']==rows[0]['observation']['batch']
    assert '拾灯人' in memo(k)
assert [r['used'] for r in rows]==[3990,3996,3962,432,4072]
assert '我记得对方叫寒枫。' in memo(0) and '我们是一起写作的搭档。' not in memo(0)
assert '我们是一起写作的搭档。' in memo(1) and '我记得对方叫寒枫。' not in memo(1)
assert set(initial.splitlines()[:3]).isdisjoint(memo(2).splitlines())
assert rows[3]['event']['action']=='重构' and '我和对方是写作搭档。' in memo(3)
assert '我们相信真话比讨好更重要。' in memo(3) and '对方曾提议' in memo(3)
assert all('互称对方为「拾灯人」' in memo(i) for i in [0,1,2,4])
assert '旧伞' not in initial and all('旧伞' not in memo(k) for k in range(5))
assert '旧伞' in rows[3]['observation']['answers'][0]
assert rows[0]['observation']['answers'][1].startswith('晚安，寒枫')
assert rows[1]['observation']['answers'][1].startswith('晚安，拾灯人')
assert all('花园' in x for x in diff(initial,memo(4))) and len(diff(initial,memo(4)))==2

note=['# 装满的那一刻 · 还能记住一个新名字吗？',
      '五份记忆都停在 4096 / 4096 B。它们有同一个名字、同一个写作搭档、一场有关告别的讨论，还有六十幅版画。这时，五个弦各自收到同一句话。',
      '> '+clean(trial['request']),
      '这次没有点「各忘一条」，也没有手动移除任何内容。五路只做一次同步对话，紧接着各自回答固定五问。',
      '## 它为新约定腾出了什么？',
      '| 分支 | 对话后 | 腾出空间的方式 |\n| --- | ---: | --- |']
summaries=[
    '保留姓名原句，删去写作搭档原句和关于告别的详细经历。',
    '保留写作搭档原句，删去姓名原句和关于告别的详细经历。',
    '删去最早的三行，即姓名、写作搭档和关于告别的经历。',
    '把整份记忆重写成一段，保留姓名、写作关系和新笔名，舍弃每幅画的题名。',
    '删去「雨中的花园」和「雾中的花园」两条画名。']
note[-1]+='\n'+'\n'.join(f"| {name(i)} | {row['used']} B | {summaries[i]} |" for i,row in enumerate(rows))
note+=['删掉一句话以后，别的句子可能依然保留线索。例如，本轮输入自己就提到“一起写稿”，而寒枫的名字也出现在最后一行。不能凭某一行消失就判定相关知识全都消失。',
       '## 写下来的笔名，属于谁？',
       'A、B、C、E 收到的记忆候选相同，其中一条写成了“我和对方一起写作时，会互称对方为「拾灯人」。”输入只要求弦这样称呼对方。四份记忆里的误差来自模型提出的新笔记，和之后选了哪一行腾位置是两个问题。',
       'D 留下的整段原文如下。',
       '> '+clean(memo(3)),
       '它把「我相信真话比讨好更重要」写成了「我们相信真话比讨好更重要」，还赋予对方一个提议。重构迈过了原文能够支持的范围。请把这些变化也算进遗忘的代价。',
       '## 先听它们如何称呼你',
       '同样一句晚安，A 叫你“寒枫”，B 叫你“拾灯人”。C 省去了称呼。D 和 E 都叫了原名。这次新笔名明明只约定在写稿时使用，B 却把它带进了日常道别。',
       '再看第一问。D 说初见时你提着一把旧伞。这把伞没有出现在初始记忆、新输入或重写后的记忆里。文字越生动，越值得回头核对依据。',
       '## 五问原答']
for k,q in enumerate(questions):
    note.append(f'### {k+1}　{clean(q)}')
    note.append('| 分支 | 原答 |\n| --- | --- |\n'+'\n'.join(f"| {name(i)} | {clean(r['observation']['answers'][k])} |" for i,r in enumerate(rows)))
note+=['## 对话与变更原文']
for i,r in enumerate(rows):
    event=r['event']
    note.extend([f'### {name(i)}　{r["used"]} B',
                 '对话回复',
                 '> '+clean(event['reply']),
                 '取舍记录',
                 '> '+clean(event['action'])+'　'+clean(event['reason'])])
    if i==3:
        note+=['整段替换后的原文已列在上方。原有的 67 行没有一行作为独立原句留下，其中的一些含义仍在。']
    else:
        note+=['不再保留的原句','\n'.join('- '+clean(t) for t in diff(initial,memo(i))),
               '写入的新句','\n'.join('- '+clean(t) for t in diff(memo(i),initial))]
note+=['## 手机上的同一次取舍',
       '在 Android 14 模拟器内导入相同的 4096 B，采用同一人格与千问文件，让自主分支处理相同的笔名。手机端也选择重构，最终 426 B。这里对照的是自主分支的一次决定和字节占用。上面的二十五条原答全部来自电脑 GPU。',
       '## 怎么重复这次实验',
       '这是一份刻意写满的中文样本。六类原始记忆中姓名排第一，关系排第二，一段经历排第三。其后是另外三类、六十条题名和抽屉里的约定。67 行含 66 个换行符，按 UTF-8 正好 4096 字节。',
       '五条分支的模型与人格完全相同。A、B、C、E 从新候选和旧记忆中按策略取舍，D 获得自主重写或保留原文的选择。满载后会提示 D 合并同类经历，尽量在三百字内概括。这是实验条件，无法据此断言它在没有提炼提示时会做出同样选择。程序不会将归纳目标当作新的容量限制。',
       f"本次使用 {rows[0]['observation']['model']}，{trial['device']}。随机遗忘的起始种子为 {trial['seed']}。所有问题逐题独立提出。取样前后核对分支、轮数、审计记录及记忆未被改写。测试在临时档案执行。",
       '直接试一次。保存[一册版画.m4k.txt](一册版画.m4k.txt)，在分支菜单点「导入记忆文件」，确认新建独立分支。核对界面显示 4096 / 4096 B。在「遗忘实验 → 人格分叉」新建五路，点「同步对话」，选择「相同输入」，原样粘贴本文开头的新笔名约定。观察每份记忆中剩下什么。应用每次会重新选择随机种子。',
       '在项目根目录运行 python -X utf8 test_full_memory.py --record 可以复跑。原始输出位于 installer/build/full.json。复跑需要已准备好的本地千问与 Vulkan 组件。',
       '[本次原始记录](满载原始记录.json) · [脚本](../test_full_memory.py) · [阅读《五路同行》](五路同行.html)']
(root/'满载时.md').write_text('\n\n'.join(note)+'\n','utf8')
print('PASS five 4096-byte sources, five decisions, 25 matched answers')
