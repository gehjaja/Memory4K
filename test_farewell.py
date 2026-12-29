"""Record the single-episode experiment on the real, local model in a disposable profile."""
from pathlib import Path
import tempfile
import json
import models
import store
import sys
from research import TRANSFER


def run(db):
    store.initialize(db)
    def act(op,**data):
        branch=store.dispatch(db,'state',dict(branch=bid))['branch']
        return store.dispatch(db,op,dict(branch=bid,rev=branch['rev'],**data))
    more=[]
    bid=1
    bid=act('example',name='告别 · 单条')['branch']
    for n in range(5):
        if n in (1,2,3):act('abstract',index=0)
        if n==4:act('forget',index=0,confirm=True,reason='空白对照')
        before=act('state')
        print(n,before['used'],before['branch']['memory'],flush=True)
        act('observe')
        after=act('state')
        if '--extra' in sys.argv:
            probe=act('observe',suite='transfer')
            state=act('state')
            shot=state['observations'][0]
            assert shot['id']==probe['ids'][0] and shot['questions']==TRANSFER
            more.append(shot['answers'])
            assert state['observations'].pop(0)==shot and state==after
        for field in ('branch','events','study','shots'):assert before[field]==after[field]
        print('  ',after['observations'][0]['answers'][3],flush=True)
    results=[x for x in after['observations'][::-1] if x['suite']=='five']
    assert [r['memory'] for r in results]==[e['after'] for e in after['events']]
    assert all(r['questions']==results[0]['questions'] for r in results)
    assert len(results)==5 and results[-1]['memory']==''
    assert after['used']==0
    if '--record' in sys.argv:
        directory=Path('installer/build')
        directory.mkdir(exist_ok=True,parents=True)
        (directory/('extra.json' if more else 'single.json')).write_text(json.dumps(dict(device=models.engine.active(),snapshots=results,events=after['events'],extra=more,transfer=TRANSFER),ensure_ascii=False,indent=2),'utf8')
    print('PASS 25 independent responses and no mutation')

if __name__=='__main__':
    models.engine.gpu=True
    with tempfile.TemporaryDirectory() as temp:
        run(Path(temp)/'farewell.sqlite3')

