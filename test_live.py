"""End-to-end inference, temporary database, no cloud credentials."""
import json
import tempfile
import time
from pathlib import Path
import models
from store import dispatch,initialize
from experiment import size

def main(db):
    initialize(db)
    def run(op,**kw):
        state=dispatch(db,'state',{})
        t=time.monotonic()
        result=dispatch(db,op,dict(branch=1,rev=state['branch']['rev'],**kw))
        new=dispatch(db,'state',{})
        print(op,round(time.monotonic()-t,1),'s',result,'used',new['used'],flush=True)
        if op=='chat':
            e=new['events'][-1]
            print(e['reply'],e['action'],e['reason'],e['after'][:100],flush=True)
        return new
    run('ping')
    run('dry')
    s=run('chat',text='你好，我叫小满，最喜欢茉莉花茶，请记住。')
    assert '小满' in s['branch']['memory'] and '茉莉' in s['branch']['memory']
    assert '24岁' not in s['branch']['memory']
    models.engine.stop()
    initialize(db)
    s=run('chat',text='你记得我的名字和喜欢的饮品吗？')
    assert '小满' in s['events'][-1]['reply'] and '茉莉' in s['events'][-1]['reply']
    run('mode',manual=True)
    m='我记得对方叫小满，最喜欢茉莉花茶。\n' + ''.join(f'第{i}次散步时天气晴朗。\n' for i in range(1,130))
    m=m.encode()[:4086].decode(errors='ignore')
    assert 4080<=size(m)<4096
    run('edit',memory=m)
    run('mode',manual=False)
    s=run('chat',text='小满是我的昵称，以后请叫我阿岚，我现在只喝红茶。')
    assert s['used']<=4096 and s['events'][-1]['action'] in ['重构','放弃写入']
    for _ in range(2):
        n=run('probe')
        print(n['shots'][0]['answers'],flush=True)
        assert n['events']==s['events'] and n['branch']==s['branch']
    print('Identical probe answers:',n['shots'][0]['answers']==n['shots'][1]['answers'])
    print('PASS')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp)/'test.db')

