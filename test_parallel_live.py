"""Two matched five-way runs with synthetic prompts. Use the actual local model and server operations with an isolated store."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
from unittest.mock import patch

import store
import experiment
import research
import models

INITIAL_SEED=20261229
FIRST='我最近在学木刻，第一件作品刻了一盏小灯。我很喜欢木头的气味。'
LAST='我和你约好了。给第一次投稿的人回信时，先说作品里最打动人的一个细节。'
SUBJECTS=['旧邮票','木风铃','小纸船','玻璃瓶','蓝雨伞']

def second(subject):
    return f'今天我们一起做的小刊物出了第一期。封面的主题是「{subject}」，我很喜欢它。'


def run(db):
    store.initialize(db)
    def state(id):
        return store.dispatch(db,'state',dict(branch=id))
    def act(id,op,**kw):
        s=state(id)
        if op.startswith('group'):
            kw.update(confirm=True,revisions=[r['rev'] for r in s['family']])
        return store.dispatch(db,op,dict(branch=id,rev=s['branch']['rev'],**kw))
    source=act(1,'example',name='六类原点',six=True)['branch']
    start=state(source)
    assert start['branch']['cap']==4096 and start['branch']['slot']==1 and start['slots'][0]['provider']=='local'
    base=start['branch']['memory']
    assert base=='\n'.join(research.EXAMPLE)
    groups=[]
    for condition in ('同样经历','第二轮不同'):
        # Only fix the experiment's elimination seed for cross-group comparison.
        # No model responses or memory decisions are substituted.
        with patch('study.secrets.randbelow',return_value=INITIAL_SEED-1):
            ids=act(source,'split',name=condition)['ids']
        bid=ids[0]
        assert all(row['memory']==base and row['turns']==0 for row in state(bid)['family'])
        assert state(ids[4])['study']['seed']==INITIAL_SEED
        stories=[[FIRST]*5,[second(sub) for sub in (SUBJECTS if groups else [SUBJECTS[0]]*5)],[LAST]*5]
        for count,texts in enumerate(stories,1):
            act(bid,'groupChat',texts=texts)
            act(bid,'groupLoss')
            family=state(bid)['family']
            assert all(x['turns']==count and experiment.size(x['memory'])<=4096 for x in family)
            print(condition,count,[experiment.size(x['memory']) for x in family],flush=True)
        before=[state(i) for i in ids]
        qids=act(bid,'groupObserve')['ids']
        snapshots=[state(i) for i in ids]
        result=[]
        for i,(a,b) in enumerate(zip(before,snapshots)):
            for field in ('branch','study','events','family','shots'):
                assert a[field]==b[field]
            obs=next(o for o in b['observations'] if o['id']==qids[i])
            assert obs['turns']==3 and obs['questions']==research.QUESTIONS
            assert obs['branch']==ids[i] and obs['memory']==b['branch']['memory']
            assert [e['input'] for e in b['events'] if e['input']]==[r[i] for r in stories]
            assert all(e['branch']==ids[i] for e in b['events'])
            result.append(dict(policy=research.POLICIES[i],observation=obs,events=b['events']))
        groups.append(dict(condition=condition,records=result))
        assert state(source)['branch']==start['branch'] and state(source)['events']==start['events']
    body=dict(device=models.engine.active(),initial=base,seed=INITIAL_SEED,groups=groups)
    if '--record' in sys.argv:
        folder=Path('installer/build')
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'parallel.json').write_text(json.dumps(body,ensure_ascii=False,indent=2),'utf8')
    print('PASS 30 chats, 30 loss attempts, 50 independent behavior probes, no observation writes to branches',flush=True)


if __name__=='__main__':
    models.engine.gpu=True
    with TemporaryDirectory() as tmp:
        run(Path(tmp)/'parallel.sqlite3')
