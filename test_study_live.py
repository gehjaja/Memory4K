"""Real model acceptance. Temporary profile only, no cloud or real experiments."""
import tempfile
from pathlib import Path
import models
import store
import sys

STORY='寒枫在一次关于人工智能伦理的讨论中，提出了赛博临终关怀的问题。我们围绕 AI 的消失、告别与商业伦理进行了长时间交流。'
SAMPLE='\n'.join([STORY,'我记得对方叫寒枫。','对方喜欢雨后的松香。','我习惯在晚安后加一个喵。','我们是一起写作的搭档。','我相信真话比讨好更重要。'])

def main(path):
    store.initialize(path)
    bid=1
    def state():return store.dispatch(path,'state',dict(branch=bid))
    def run(op,**kw):
        s=state()
        group=op.startswith('group')
        if group:kw.update(revisions=[r['rev'] for r in s['family']],confirm=True)
        out=store.dispatch(path,op,dict(branch=bid,rev=s['branch']['rev'],**kw))
        after=state()
        assert after['used']<=4096
        if op in ('observe','groupObserve'):
            assert after['branch']==s['branch'] and after['events']==s['events']
            print('probe',after['observations'][0]['answers'],flush=True)
        if op=='abstract':
            e=after['events'][-1]
            print(e['action'],e['reason'],after['branch']['memory'].split('\n')[0],after['used'],flush=True)
            assert after['used']<=s['used']
        return out
    bid=run('portable',name='样本',format='memory4k-1',memory=SAMPLE,persona=state()['branch']['persona'],cap=4096)['branch']
    if '--fast' not in sys.argv:run('observe')
    for _ in range(3):run('abstract',index=0)
    print('chain',state()['study']['tags'][0])
    if '--fast' not in sys.argv:run('observe')
    bid=run('split',name='分叉')['branch']
    run('groupLoss')
    print('loss',[r['memory'] for r in state()['family']],flush=True)
    if '--fast' not in sys.argv:
        run('groupChat',texts=['我今天开始学习画水彩了，你有什么想叮嘱我的？']*5)
        assert all(row['turns']==1 for row in state()['family'])
        run('groupObserve')
        assert len(state()['observations'])==7
        for x in state()['observations'][:5]:print(x['branch'],x['answers'][1])
        # Simulate explicit submission of the same preview used by the archive UI.
        bid=run('example',name='交还')['branch']
        run('forget',index=0,confirm=True,reason='只在实验台记录的理由')
        assert state()['used']==0
        preview='这是你过去的记忆中曾有、后来被移除的一段文字。\n「'+STORY+'」\n现在读到它，你怎么理解过去的自己？'
        run('chat',text=preview)
        answer=state()['events'][-1]
        assert answer['before']=='' and answer['input']==preview and answer['reply']
        print('return',answer['reply'],answer['action'],state()['used'],flush=True)
    print('PASS isolated run',models.engine.active(),flush=True)

if __name__=='__main__':
    models.engine.gpu='--cpu' not in sys.argv
    with tempfile.TemporaryDirectory() as tmp: main(Path(tmp)/'sample.db')

