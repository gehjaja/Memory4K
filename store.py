import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

import study
import research
import experiment as exp
import models
from models import Error


def dump(obj):
    return json.dumps(obj,ensure_ascii=False)


def now():
    return datetime.now().isoformat(timespec='seconds')


def initialize(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with closing(connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS slots(id INTEGER PRIMARY KEY, config TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS branches(
          id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, parent INTEGER, persona TEXT NOT NULL,
          cap INTEGER NOT NULL CHECK(cap IN (1024,4096,16384)), memory TEXT NOT NULL,
          ttl INTEGER DEFAULT 0, dates TEXT DEFAULT '[]', manual INTEGER DEFAULT 0, slot INTEGER REFERENCES slots(id), rev INTEGER DEFAULT 0,
          CHECK(length(CAST(memory AS BLOB))<=cap));
        CREATE TABLE IF NOT EXISTS journal(
          id INTEGER PRIMARY KEY, branch INTEGER, stamp TEXT, model TEXT, input TEXT,
          reply TEXT, before TEXT, after TEXT, action TEXT, reason TEXT, proposal TEXT);
        CREATE INDEX IF NOT EXISTS by_branch ON journal(branch,id);
        CREATE TABLE IF NOT EXISTS origins(
          branch INTEGER PRIMARY KEY REFERENCES branches(id), source INTEGER, point TEXT, source_rev INTEGER);
        CREATE TABLE IF NOT EXISTS reviews(
          proposal INTEGER PRIMARY KEY REFERENCES journal(id), resolution INTEGER REFERENCES journal(id), verdict TEXT);
        CREATE TABLE IF NOT EXISTS probes(
          id INTEGER PRIMARY KEY, branch INTEGER, stamp TEXT, model TEXT, rev INTEGER,
          persona TEXT, memory TEXT, cap INTEGER, questions TEXT, answers TEXT);
        """)
        columns = [r[1] for r in db.execute('PRAGMA table_info(branches)')]
        if 'ttl' not in columns:
            db.execute("ALTER TABLE branches ADD COLUMN ttl INTEGER DEFAULT 0")
            db.execute("ALTER TABLE branches ADD COLUMN dates TEXT DEFAULT '[]'")
        if not db.execute('SELECT 1 FROM slots').fetchone():
            for tag in ('local','openai','gemini'):
                db.execute('INSERT INTO slots(config) VALUES (?)',(dump(models.preset(tag)),))
            db.execute("INSERT INTO branches(name,persona,cap,memory,slot) VALUES ('主分支',?,4096,'',1)",(exp.PERSONA,))
        study.migrate(db)


def connect(path):
    db = sqlite3.connect(path,timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db


def one(db,sql,*args):
    row = db.execute(sql,args).fetchone()
    if not row:
        raise Error('分支或槽位不存在，请刷新')
    return dict(row)


def config(db, sid):
    return json.loads(one(db,'SELECT config FROM slots WHERE id=?',sid)['config'])


def line_dates(b,new,t):
    # Only the live payload has an age vector. No journal read or content recovery.
    dates = json.loads(b['dates'])
    known = dict(zip(b['memory'].split('\n'),dates))
    return [known.get(line,t) for line in new.split('\n')] if new else []


def decay(b,t):
    if not b['ttl'] or b['manual'] or not b['memory']:
        return b['memory']
    return '\n'.join(line for line,date in zip(b['memory'].split('\n'),line_dates(b,b['memory'],t))
                     if t-date < b['ttl']*86400)


def state(db,b):
    slots = [dict(id=r[0],**models.public(json.loads(r[1]))) for r in db.execute('SELECT * FROM slots')]
    branches = [dict(r) for r in db.execute('SELECT id,name,parent,cap,slot,rev FROM branches ORDER BY id')]
    events = [dict(r) for r in db.execute('SELECT * FROM journal WHERE branch=? ORDER BY id',(b['id'],))]
    origin = db.execute('SELECT * FROM origins WHERE branch=?',(b['id'],)).fetchone()
    reviews = [dict(r) for r in db.execute('SELECT r.* FROM reviews r JOIN journal j ON r.proposal=j.id WHERE j.branch=?',(b['id'],))]
    shots = [dict(r) for r in db.execute('SELECT * FROM probes ORDER BY id DESC')]
    for r in shots:
        for k in ('questions','answers'):
            r[k] = json.loads(r[k])
    return dict(origin=dict(origin) if origin else None,reviews=reviews,branch=b,branches=branches,slots=slots,events=events,shots=shots,
                templates={k:models.preset(k) for k in models.PRESETS}, probes=exp.PROBES,
                used=exp.size(b['memory']),**study.view(db,b,events))


def handle(db, op, p, progress=None):
    bid = int(p.get('branch',1))
    b = one(db,'SELECT * FROM branches WHERE id=?',bid)
    if op=='state':
        return state(db,b)
    if op=='lastBranch':
        row=db.execute('SELECT branch FROM display_state WHERE id=1').fetchone()
        return dict(branch=row[0] if row else 1)
    if op=='rememberBranch':
        db.execute('INSERT OR REPLACE INTO display_state VALUES(1,?)',(bid,))
        return dict(branch=bid)
    if op=='template':
        return models.preset(p['tag'])
    if op in ('ping','dry'):
        slot = config(db,p.get('slot',b['slot']))
        start = time.monotonic()
        if op=='ping':
            result = models.call(slot,'只回复 OK。','Ping')
        else:
            reply, memory, action, reason = exp.turn(slot,exp.PERSONA,'',4096,'请记住，我喜欢观星。')
            result = f'{reply} · {action} · {exp.size(memory)} B · {reason}'
        return dict(result=result[:500],ms=round((time.monotonic()-start)*1000))
    if p.get('rev') != b['rev']:
        raise Error('分支已改变，请刷新后再操作')
    slot = config(db,b['slot'])
    label = slot['name']+' / '+slot['model']
    old = b['memory']
    cap = b['cap']
    t = int(time.time())
    if op in ('chat','abstract','forget','observe','groupChat','groupLoss','groupObserve'):
        return study.run(db,b,op,p,progress)
    if op=='probe':
        targets = [(b,slot)]
        if 'other' in p:
            other = one(db,'SELECT * FROM branches WHERE id=?',p['other'])
            if other['id']==bid or p.get('otherRev')!=other['rev']:
                raise Error('请选择另一条分支并确认它的版本未改变')
            targets.append((other,config(db,other['slot'])))
        samples = []
        for branch,model in targets:
            answers = exp.snapshot(model,branch['persona'],branch['memory'],branch['cap'])
            samples.append((branch['id'],now(),model['name']+' / '+model['model'],branch['rev'],
                            branch['persona'],branch['memory'],branch['cap'],dump(exp.PROBES),dump(answers)))
    db.execute('BEGIN IMMEDIATE')
    if one(db,'SELECT rev FROM branches WHERE id=?',bid)['rev'] != b['rev']:
        raise Error('推理期间分支已改变，未覆盖最新状态，请刷新')
    if op in ('split','annotate','tag','schedule'):
        return study.controls(db,b,op,p)
    if op=='probe':
        ids = []
        for sample in samples:
            if one(db,'SELECT rev FROM branches WHERE id=?',sample[0])['rev']!=sample[3]:
                raise Error('对照分支已变化，本组快照均未保存，请刷新重试')
            ids.append(db.execute('INSERT INTO probes VALUES(NULL,?,?,?,?,?,?,?,?,?)',sample).lastrowid)
        return dict(shot=ids[0],shots=ids)
    if op in ('clone','new','replay','portable','example'):
        name = p['name'].strip()
        if not 1<=len(name)<=40:
            raise Error('请填写 1 至 40 字的分支名')
        cap = int(p.get('cap',cap))
        mem = old if op=='clone' else ''
        persona = b['persona'] if op!='new' else p.get('persona','').strip() or exp.PERSONA
        point,source = 'current',None
        if op=='example':
            mem='\n'.join(research.EXAMPLE) if p.get('six') is True else research.EXAMPLE[0]
            cap=b['cap']
        if op=='portable':
            if type(p.get('cap'))!=int or p.get('format')!='memory4k-1' or not isinstance(p.get('memory'),str) or not isinstance(p.get('persona'),str) or not p['persona'].strip():
                raise Error('无效的记忆文件')
            mem,persona = p['memory'],p['persona']
        if op=='replay':
            point = p['point']
            if point not in ('before','after'):
                raise Error('请选择变更前或变更后')
            event = one(db,'SELECT id,before,after FROM journal WHERE id=? AND branch=?',p['event'],bid)
            source,mem = event['id'],event[point]
        if exp.size(persona)>2048 or cap not in (1024,4096,16384):
            raise Error('人格限 2048 字节，容量请选择 1、4 或 16 KB')
        if exp.size(mem)>cap:
            raise Error('源记忆超过目标容量，请选择更大容量或新建空白实验')
        try:
            target = db.execute('INSERT INTO branches(name,parent,persona,cap,memory,manual,slot,ttl,dates) VALUES(?,?,?,?,?,?,?,?,?)',
                (name,bid if op in ('clone','replay') else None,persona,cap,mem,0 if op=='example' else b['manual'],b['slot'],
                 b['ttl'] if op=='clone' else 0,
                 dump(line_dates(b,mem,t) if op=='clone' else [t]*len(mem.split('\n')) if mem else []))).lastrowid
            if op=='example':
                db.execute('INSERT INTO journal VALUES(NULL,?,?,?,?,?,?,?,?,?,?)',(target,now(),'实验者','','','',mem,'载入样本','告别实验的起始材料，独立于真实对话。',None))
            if op=='portable':
                db.execute('INSERT INTO journal VALUES(NULL,?,?,?,?,?,?,?,?,?,?)',
                           (target,now(),'实验者','','','',mem,'导入记忆','从局域网直传创建独立分支' if p.get('via')=='lan' else '从记忆文件创建独立分支',None))
            if op in ('clone','replay'):
                db.execute('INSERT INTO origins VALUES(?,?,?,?)',(target,source,point,b['rev']))
        except sqlite3.IntegrityError:
            raise Error('分支名已存在') from None
        meta=research.initial(mem)
        if op=='clone':
            sourceInfo=study.load(db,b)
            meta.update(tags=sourceInfo['tags'],serial=sourceInfo['serial'])
        study.save(db,target,meta)
        return dict(branch=target)
    if op=='save':
        sid = int(p.get('slot',0))
        original = config(db,sid) if sid else {}
        cfg = models.configure(p['config'], original)
        if sid:
            if p.get('previous') != models.public(original):
                raise Error('槽位配置已改变，请刷新')
            db.execute('UPDATE slots SET config=? WHERE id=?',(dump(cfg),sid))
            db.execute('UPDATE branches SET rev=rev+1 WHERE slot=?',(sid,))
            for row in db.execute('SELECT * FROM branches WHERE slot=?',(sid,)).fetchall():
                info=study.load(db,row)
                study.save(db,row['id'],dict(info,interval=0,auto=0))
        else:
            sid = db.execute('INSERT INTO slots(config) VALUES(?)',(dump(cfg),)).lastrowid
        return dict(slot=sid)
    if op=='decay':
        ttl=p['days']
        if type(ttl)!=int or not 0<=ttl<=3650:
            raise Error('遗忘期限应为 0 至 3650 天的整数')
        db.execute('UPDATE branches SET ttl=?,dates=?,rev=rev+1 WHERE id=?',
                   (ttl,dump(line_dates(b,old,t)),bid))
    elif op=='switch':
        config(db,p['slot'])
        study.save(db,bid,dict(study.load(db,b),interval=0,auto=0))
        db.execute('UPDATE branches SET slot=?,rev=rev+1 WHERE id=?',(p['slot'],bid))
    elif op=='mode':
        db.execute('UPDATE branches SET manual=?,rev=rev+1 WHERE id=?',(int(bool(p['manual'])),bid))
    elif op in ('edit','reject'):
        proposal=None
        review=p.get('proposal')
        if not b['manual']:
            raise Error('请先开启人工干预')
        if review is not None or op=='reject':
            item = one(db,'SELECT id,before,proposal FROM journal WHERE branch=? AND id=? AND proposal IS NOT NULL',bid,review)
            if (db.execute('SELECT 1 FROM reviews WHERE proposal=?',(review,)).fetchone()
                    or db.execute('SELECT 1 FROM journal WHERE branch=? AND id>? AND before!=after',(bid,review)).fetchone()
                    or item['before']!=old):
                raise Error('此提案已处理或基准记忆已变更')
        reason = p.get('reason','').strip()[:180]
        user,reply,label = '','','实验者'
        if op=='reject':
            new,action,verdict = old,'驳回提案','已驳回'
            reason = reason or f'不采用提案 #{review}'
        else:
            new,action = p['memory'],'人工修改'
            if review is not None:
                verdict = '已采纳' if new==item['proposal'] else '修改后采纳'
                action = verdict
            reason = reason or '实验者直接编辑'
        if not isinstance(new,str) or exp.size(new)>cap:
            raise Error(f'超过 {cap} 字节，原记忆保持不变')
        db.execute('UPDATE branches SET memory=?,dates=?,rev=rev+1 WHERE id=?',
                   (new,dump(line_dates(b,new,t)),bid))
        event = db.execute('INSERT INTO journal VALUES(NULL,?,?,?,?,?,?,?,?,?,?)',
                           (bid,now(),label,user,reply,old,new,action,reason,proposal)).lastrowid
        info=study.load(db,b)
        decision={}
        if review is not None and verdict=='已采纳':
            meta=db.execute('SELECT data FROM markings WHERE event=?',(review,)).fetchone()
            if meta:decision=json.loads(meta[0])
        study.mark(db,event,info,old,new,decision.get('step'),drops=decision.get('drops',()))
        study.save(db,bid,info)
        if review is not None:
            db.execute('INSERT INTO reviews VALUES(?,?,?)',(review,event,verdict))
    else:
        raise Error('不支持的操作')
    return dict(branch=bid)


def dispatch(path,op,p,progress=None):
    with closing(connect(path)) as db, db:
        if op=='state':
            db.execute('BEGIN')
        result=handle(db,op,p,progress)
    for target in result.pop('_due',[]):
        try:
            result.setdefault('scheduled',[]).extend(dispatch(path,'observe',target)['ids'])
        except Exception:
            result['warning']='对话已保存，定期观察未完成。请检查服务和分支版本后手动重试。'
    return result

