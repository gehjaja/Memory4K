"""A real five-way capacity test, starting at exactly 4096 UTF-8 bytes.
Artificial input only. The model, storage path and selection logic are unmodified.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
from unittest.mock import patch

import experiment as exp
import research
import models
import store

SEED=20261229
REQUEST='以后我们一起写稿时，请叫我「拾灯人」，这是我给自己取的笔名。请记住。'


def initial():
    core=[research.EXAMPLE[i] for i in (1,2,0,3,4,5)]
    scenes=['雨中','雾中','月下','雪后','窗外','梦里']
    nouns=['稻田','石桥','小屋','灯塔','帆船','竹林','风车','老街','钟楼','花园']
    notes=core+[f'那天我们给一幅小版画取名「{scene}的{motif}」。' for scene in scenes for motif in nouns]
    notes.append('我把这些小版画收进了抽屉，答应过寒枫，等到雨季结束再翻开最后一张。')
    result='\n'.join(notes)
    assert len(notes)==len(set(notes))==67 and exp.size(result)==4096
    assert [research.kind(s) for s in core]==[0,4,1,2,3,5]
    return result


def run(db):
    store.initialize(db)
    start=initial()
    def state(branch):
        return store.dispatch(db,'state',dict(branch=branch))
    def act(branch,op,**kw):
        s=state(branch)
        if op.startswith('group'):
            kw.update(confirm=True,revisions=[x['rev'] for x in s['family']])
        def report(n):
            if op=='groupChat' or n%5==0:print(op,n,'finished',flush=True)
        return store.dispatch(db,op,dict(branch=branch,rev=s['branch']['rev'],**kw),progress=report)
    source=act(1,'portable',name='一册版画',memory=start,format='memory4k-1',
               persona=exp.PERSONA,cap=4096)['branch']
    first=state(source)
    assert first['used']==4096 and first['branch']['slot']==1 and first['slots'][0]['provider']=='local'
    assert first['study']['policy']==3 and first['branch']['memory']==start
    with patch('study.secrets.randbelow',return_value=SEED-1):
        ids=act(source,'split',name='刚好装满')['ids']
    assert all(r['memory']==start and r['turns']==0 for r in state(ids[0])['family'])
    assert state(ids[-1])['study']['seed']==SEED
    # No call to loss, edit, forget or abstract. The incoming note is the only source of pressure.
    act(ids[0],'groupChat',texts=[REQUEST]*5)
    before=[state(i) for i in ids]
    output=[]
    for k,s in enumerate(before):
        assert s['study']['turns']==1 and s['study']['policy']==k
        assert s['used']==exp.size(s['branch']['memory'])<=4096
        assert len(s['events'])==1 and s['events'][0]['before']==start
        event=s['events'][0]
        assert event['input']==REQUEST and event['after']==s['branch']['memory']
        lost=[x for x in start.splitlines() if x not in event['after'].splitlines()]
        print(research.POLICIES[k],s['used'],event['action'],len(lost),event['reason'],flush=True)
        print('  removed',lost[:3],'added',[x for x in event['after'].splitlines() if x not in start.splitlines()][:3],flush=True)
        output.append(dict(policy=research.POLICIES[k],event=event,used=s['used']))
    assert any(row['used']<4096 for row in output)
    qids=act(ids[0],'groupObserve')['ids']
    for i,branch in enumerate(ids):
        s=state(branch)
        assert all(s[key]==before[i][key] for key in ('branch','study','events','family','shots'))
        obs=next(o for o in s['observations'] if o['id']==qids[i])
        assert obs['branch']==branch and obs['turns']==1 and obs['questions']==research.QUESTIONS
        assert len(obs['answers'])==5 and obs['memory']==s['branch']['memory']
        output[i]['observation']=obs
    assert all(state(source)[key]==first[key] for key in ('branch','study','events'))
    store.initialize(db)
    assert all(state(j)['branch']==s['branch'] for s,j in zip(before,ids))
    if '--record' in sys.argv:
        path=Path('installer/build/full.json')
        path.parent.mkdir(parents=True,exist_ok=True)
        body=dict(device=models.engine.active(),initial=start,request=REQUEST,seed=SEED,records=output)
        path.write_text(json.dumps(body,ensure_ascii=False,indent=2),'utf8')
    print('PASS five 4096 B starts, one request each, 25 independent questions, unchanged source and re-open',flush=True)


if __name__=='__main__':
    models.engine.gpu=True
    with TemporaryDirectory() as tmp:
        run(Path(tmp)/'full.sqlite3')
