"""Research persistence. Inference plans are computed only from live branch rows."""
import copy
import json
import time
from datetime import datetime
import secrets

import experiment as exp
import research as lab
from models import Error


def dump(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'))


def now():
    return datetime.now().isoformat(timespec='seconds')


def migrate(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS display_state(
        id INTEGER PRIMARY KEY CHECK(id=1), branch INTEGER NOT NULL REFERENCES branches(id));
    CREATE TABLE IF NOT EXISTS study(
        branch INTEGER PRIMARY KEY REFERENCES branches(id), family INTEGER NOT NULL, info TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS families ON study(family);
    CREATE TABLE IF NOT EXISTS markings(
        event INTEGER PRIMARY KEY REFERENCES journal(id), data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS observations(
        id INTEGER PRIMARY KEY, branch INTEGER NOT NULL REFERENCES branches(id), body TEXT NOT NULL);
    """)
    for bid,memory,turns in db.execute("""SELECT id,memory,
            (SELECT count(*) FROM journal j WHERE j.branch=b.id AND j.input!='')
            FROM branches b WHERE NOT EXISTS(SELECT 1 FROM study s WHERE b.id=s.branch)"""):
        save(db,bid,lab.initial(memory,turns))


def save(db,bid,info):
    db.execute('INSERT OR REPLACE INTO study VALUES(?,?,?)',(bid,info['groupId'],dump(info)))


def load(db,b):
    row=db.execute('SELECT info FROM study WHERE branch=?',(b['id'],)).fetchone()
    info=json.loads(row[0]) if row else lab.initial(b['memory'])
    if len(info['tags'])!=len(lab.lines(b['memory'])):
        meta=lab.initial(b['memory'])
        info.update(tags=meta['tags'],serial=meta['serial'])
    return info


def members(db,group):
    return [dict(row) for row in db.execute(
        'SELECT b.* FROM branches b JOIN study s ON b.id=s.branch WHERE s.family=? ORDER BY id',(group,))]


def view(db,b,events):
    info=load(db,b)
    notes={r[0]:json.loads(r[1]) for r in db.execute(
        'SELECT event,data FROM markings JOIN journal ON event=journal.id WHERE branch=?',(b['id'],))}
    for e in events:
        if e['id'] in notes:e['mark']=notes[e['id']]
    family=[]
    if info['groupId']:
        for row in members(db,info['groupId']):
            member=load(db,row)
            last=db.execute("SELECT reply FROM journal WHERE branch=? AND input!='' ORDER BY id DESC LIMIT 1",(row['id'],)).fetchone()
            why=db.execute('SELECT action,reason FROM journal WHERE branch=? ORDER BY id DESC LIMIT 1',(row['id'],)).fetchone()
            family.append(dict(why=' · '.join(why) if why else '',id=row['id'],name=row['name'],slot=row['slot'],rev=row['rev'],manual=row['manual'],
                              policy=member['policy'],memory=row['memory'],turns=member['turns'],last=last[0] if last else ''))
    records=[dict(json.loads(r[1]),id=r[0]) for r in db.execute('SELECT id,body FROM observations ORDER BY id DESC')]
    groups=[dict(id=row[0],name=row[1].rsplit(' · ',1)[0]) for row in db.execute('SELECT id,name FROM branches JOIN study ON branches.id=study.branch WHERE family=branches.id ORDER BY id DESC')]
    return dict(groups=groups,example=lab.EXAMPLE,study=info,family=family,observations=records,questions=lab.QUESTIONS,transfer=lab.TRANSFER,axes=lab.AXES,
                types=lab.TYPES,policies=lab.POLICIES,patterns=lab.PATTERNS)


def fork(db,b,p):
    name=p.get('name','').strip()
    if not 1<=len(name)<=30:raise Error('实验组名称应为 1 至 30 字')
    info=load(db,b)
    ids=[]
    stamp=secrets.randbelow(2147483646)+1
    for i,policy in enumerate(lab.POLICIES):
        title=f'{name} · {chr(65+i)} {policy}'
        if db.execute('SELECT 1 FROM branches WHERE name=?',(title,)).fetchone():raise Error('已有同名实验，请换个名字。')
        bid=db.execute("""INSERT INTO branches(name,parent,persona,cap,memory,slot,ttl,dates)
                       VALUES(?,?,?,?,?,?,?,?)""",(title,b['id'],b['persona'],b['cap'],b['memory'],b['slot'],b['ttl'],b['dates'])).lastrowid
        ids.append(bid)
        db.execute("INSERT INTO origins VALUES(?,NULL,'current',?)",(bid,b['rev']))
        save(db,bid,dict(info,policy=i,groupId=ids[0],seed=stamp,turns=0,interval=0,auto=0))
    return dict(branch=ids[0],ids=ids)


def revision(db,b):
    row=db.execute('SELECT rev FROM branches WHERE id=?',(b['id'],)).fetchone()
    if not row or row[0]!=b['rev']:raise Error('推理期间分支已改变，结果未覆盖最新状态，请刷新。')


def controls(db,b,op,p):
    info=load(db,b)
    if op=='split':return fork(db,b,p)
    if op=='annotate':
        row=db.execute('SELECT body FROM observations WHERE branch=? AND id=?',(b['id'],p['id'])).fetchone()
        if not row:raise Error('请选择当前分支的观察。')
        obj=json.loads(row[0])
        idx=p['index']
        labels=p['labels']
        if (type(idx)!=int or idx not in range(len(obj['answers'])) or not isinstance(labels,list)
                or any(type(k)!=int or k not in range(5) for k in labels) or len(labels)>5
                or not isinstance(p['note'],str) or exp.size(p['note'])>1024):raise Error('标注格式不正确或超过 1024 B')
        if obj['notes'][idx]!=p.get('previous'):raise Error('这条标注已经改变，请刷新。')
        obj['notes'][idx]=dict(labels=sorted(set(labels)),note=p['note'].strip())
        db.execute('UPDATE observations SET body=? WHERE id=?',(dump(obj),p['id']))
        return dict(branch=b['id'])
    if op=='tag':
        index=p['index']
        value=p['kind']
        if type(index)!=int or not 0<=index<len(info['tags']) or type(value)!=int or value not in range(6):
            raise Error('无效的分类或记忆行')
        tag=info['tags'][index]
        if tag[0]==value:return dict(branch=b['id'])
        why=f'第 {index+1} 行从{lab.TYPES[tag[0]]}改为{lab.TYPES[value]}。仅调整实验标签。'
        tag[0]=value
        action='分类校正'
    elif op=='schedule':
        interval,auto=p['interval'],p['auto']
        if type(interval)!=int or type(auto)!=int or not 0<=interval<=1000 or not 0<=auto<=1000:
            raise Error('间隔需为 0 至 1000 的整数。')
        if (interval or auto) and p.get('confirm') is not True:raise Error('启用定期操作前请确认模型调用。')
        info.update(interval=interval,auto=auto)
        action='实验设置'
        why='行为观察'+(f'每 {interval} 轮' if interval else '关闭')+'，自动抽象'+(f'每 {auto} 轮' if auto else '关闭')+'。'
    else:raise Error('未知研究设置')
    db.execute('INSERT INTO journal VALUES(NULL,?,?,?,?,?,?,?,?,?,?)',
               (b['id'],now(),'实验者','','',b['memory'],b['memory'],action,why,None))
    save(db,b['id'],info)
    db.execute('UPDATE branches SET rev=rev+1 WHERE id=?',(b['id'],))
    return dict(branch=b['id'])


def mark(db,event,info,before,after,step=None,draft=False,drops=()):
    meta=dict(step=step)
    if drops:meta['drops']=drops
    if before!=after:meta.update(prior=info['tags'].copy())
    if not draft:lab.remap(info,before,after,step,drops)
    if before!=after or step is not None or drops:
        db.execute('INSERT INTO markings VALUES(?,?)',(event,dump(meta)))


def plan(b,info,slot,op,p,t):
    from store import decay,line_dates
    label=slot['name']+' / '+slot['model']
    events=[]
    work=dict(b)
    def add(new,action,why,user='',reply='',model=label,step=None,intervention=False):
        old=work['memory']
        if exp.size(new)>b['cap']:raise Error('记忆超限，取消本次实验。')
        proposal=None
        if b['manual'] and new!=old and not intervention:
            proposal,new,action=new,old,'暂缓 · '+action
        drops=info.pop('_drops',())
        events.append((b['id'],now(),model,user,reply,old,new,action,why,proposal,dict(step=step,drops=drops)))
        if proposal is None:lab.remap(info,old,new,step,drops)
        work.update(dates=dump(line_dates(work,new,t)),memory=new)
    def compress(index):
        if type(index)!=int or index not in range(len(info['tags'])) or not lab.lines(work['memory'])[index].strip():
            raise Error('请选择有效的记忆行。')
        if info['tags'][index][1]>=3:raise Error('这条记忆已经完成三次提炼。')
        result=lab.operation(slot,b['persona'],work['memory'],b['cap'],index,info['tags'][index][1])
        add(*result,step=index if result[0]!=work['memory'] else None)
    if op=='chat':
        user=p['text'].strip()
        if not user or exp.size(user)>4096:raise Error('本轮输入须为 1 至 4096 字节')
        live=decay(b,t)
        if live!=b['memory']:
            add(live,'时间衰减',f"移除达到 {b['ttl']} 天未改写的记忆行",model='实验时钟')
        controlled=info['policy']!=3
        reply,new,action,why=exp.turn(slot,b['persona'],live,b['cap'],user,selection=info if controlled else None)
        add(new,action,why,user,reply)
        info['turns']+=1
        if not b['manual'] and info['auto'] and info['turns']%info['auto']==0:
            index=lab.auto_target(info,work['memory'])
            if index is not None:
                try:compress(index)
                except Error:add(work['memory'],'抽象未完成','模型请求或输出无效，本轮对话仍保留。')
    elif op=='abstract':compress(p['index'])
    elif op=='forget':
        if p.get('confirm') is not True or type(p.get('index'))!=int:raise Error('请确认要遗忘的记忆。')
        result=lab.forget(slot,b,info,p['index'])
        add(result[0],result[1],p.get('reason','').strip()[:180] or result[2],model='实验者',intervention=True)
    elif op=='loss':
        result=lab.forget(slot,b,info)
        add(*result,model=label if info['policy']==3 else '实验条件')
    return work,info,events


def run(db,b,op,p,progress=None):
    from store import config
    group=op in ('groupChat','groupLoss','groupObserve')
    info=load(db,b)
    targets=members(db,info['groupId']) if group and info['groupId'] else [b]
    if group:
        if len(targets)!=5 or [x['rev'] for x in targets]!=p.get('revisions'):
            raise Error('实验组不完整或版本已改变，请刷新。')
        if p.get('confirm') is not True:raise Error('请先确认分支和调用次数。')
        if op!='groupObserve' and any(x['manual'] for x in targets):raise Error('请先将五个分支都切回自主取舍。')
        if op=='groupChat' and (not isinstance(p.get('texts'),list) or len(p['texts'])!=5 or
                any(not isinstance(s,str) or not s.strip() or exp.size(s.strip())>4096 for s in p['texts'])):
            raise Error('每个分支需要 1 至 4096 字节的输入。')
    jobs=[(row,load(db,row),config(db,row['slot'])) for row in targets]
    if group and op!='groupObserve' and len({item['turns'] for _,item,_ in jobs})!=1:
        raise Error('对话轮数不齐，请先单独补齐较少的分支。')
    suite=p.get('suite','five')
    if suite not in ('five','transfer'):raise Error('请选择已有题组。')
    questions=lab.TRANSFER if suite=='transfer' else lab.QUESTIONS
    samples=[]
    plans=[]
    t=int(time.time())
    batch=secrets.token_hex(8)
    completed=0
    for i,(row,study,slot) in enumerate(jobs):
        if op in ('observe','groupObserve'):
            system=exp.context(row['persona'],row['memory'],row['cap'],'probe')
            answers=[]
            for q in questions:
                if progress:progress(completed)
                answers.append(exp.call(slot,system,q))
                completed+=1
            samples.append(dict(branch=row['id'],stamp=now(),rev=row['rev'],model=slot['name']+' / '+slot['model'],
                persona=row['persona'],cap=row['cap'],memory=row['memory'],turns=study['turns'],batch=batch,
                suite=suite,questions=questions,answers=answers,notes=[None]*len(answers)))
        else:
            args={'text':p['texts'][i]} if op=='groupChat' else p
            task={'groupChat':'chat','groupLoss':'loss'}.get(op,op)
            if progress:progress(completed)
            plans.append(plan(row,copy.deepcopy(study),slot,task,args,t))
            completed+=1
    db.execute('BEGIN IMMEDIATE')
    for row in targets:revision(db,row)
    if progress:progress(completed)
    if samples:
        return dict(ids=[db.execute('INSERT INTO observations(branch,body) VALUES(?,?)',
                         (sample['branch'],dump(sample))).lastrowid for sample in samples])
    due=[]
    for (row,prior,_),(work,meta,events) in zip(jobs,plans):
        for e in events:
            event=db.execute('INSERT INTO journal VALUES(NULL,?,?,?,?,?,?,?,?,?,?)',e[:-1]).lastrowid
            mark(db,event,prior,e[5],e[6],draft=e[9] is not None,**e[-1])
        db.execute('UPDATE branches SET memory=?,dates=?,rev=rev+1 WHERE id=?',(work['memory'],work['dates'],row['id']))
        save(db,row['id'],meta)
        if op in ('chat','groupChat') and meta['interval'] and meta['turns']%meta['interval']==0:
            due.append(dict(branch=row['id'],rev=row['rev']+1))
    return dict(branch=b['id'],_due=due)

