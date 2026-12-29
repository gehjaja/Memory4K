"""Version 2 contracts. All profiles and responses are synthetic."""
from contextlib import closing
import json
from unittest import TestCase
from unittest.mock import patch

import test_lab
from test_lab import decision
from test_study_live import STORY,SAMPLE
import store
import research
import experiment as exp
from models import Error


class Study(TestCase):
    setUp=test_lab.Tests.setUp
    request=test_lab.Tests.request
    state=test_lab.Tests.state

    def start(self,memory=SAMPLE):
        self.id=self.request('portable',name='样本',format='memory4k-1',persona='独立测试人格',memory=memory,cap=4096)['branch']

    def group(self,op,**kw):
        return self.request(op,revisions=[x['rev'] for x in self.state()['family']],confirm=True,**kw)

    def test_switch_branch_restart(self):
        self.start()
        before=self.state()
        self.assertEqual(self.request('lastBranch')['branch'],1)
        self.request('rememberBranch')
        store.initialize(self.db)
        self.assertEqual(store.dispatch(self.db,'lastBranch',{})['branch'],self.id)
        self.assertEqual(before,self.state())

    def test_transfer_suite(self):
        self.start(STORY)
        before=self.state()
        with patch('experiment.call',return_value='回答') as send:
            self.request('observe',suite='transfer')
        self.assertEqual([c.args[2] for c in send.call_args_list],research.TRANSFER)
        self.assertNotIn('告别',str(research.TRANSFER))
        after=self.state()
        snap=after['observations'].pop()
        self.assertEqual(snap['questions'],research.TRANSFER)
        self.assertEqual(after,before)
        with self.assertRaises(Error):self.request('observe',suite='custom')
        self.id=self.request('split',name='三问')['branch']
        with patch('experiment.call',return_value='回答') as send:
            self.group('groupObserve',suite='transfer')
        self.assertEqual(send.call_count,15)
        self.assertEqual(len(self.state()['observations']),6)

    def test_taxonomy_and_byte_limit(self):
        self.start()
        s=self.state()
        self.assertEqual([n[0] for n in s['study']['tags']],[1,0,2,3,4,5])
        for text,i in [('你叫寒枫',0),('第一次认识你的那天发生了什么',1),('我在意告别。',5),('你喜欢我在说话时加上喵',3),('你如何称呼我',4),('对方喜欢茉莉花茶',2)]:
            self.assertEqual(research.kind(text),i)
        self.request('tag',index=0,kind=2)
        self.assertEqual(self.state()['used'],len(SAMPLE.encode()))
        self.id=self.request('clone',name='对照')['branch']
        self.assertEqual(self.state()['study']['tags'][0][0],2)
        self.request('tag',index=0,kind=5)
        self.assertEqual(self.state()['study']['tags'][0][0],5)
        self.assertEqual(store.dispatch(self.db,'state',{'branch':2})['study']['tags'][0][0],2)

    def test_extract_and_skepticism(self):
        self.assertFalse(research.grounded('对方不喜欢告别。','对方喜欢告别。'))
        self.assertTrue(research.grounded('对方不喜欢告别时没有人解释。','不喜欢告别。'))
        e=test_lab.Tests.chat(self,decision('add','我记得对方叫小满，可能偏爱花茶。'))
        self.assertEqual(e['action'],'来源存疑')
        raw='我记得对方叫小满。我记得对方喜欢我说话时加上喵。\\n我和对方约定以后是搭档。'
        e=test_lab.Tests.chat(self,decision('add',raw))
        self.assertEqual(len(e['after'].splitlines()),3)
        self.assertEqual([x[0] for x in self.state()['study']['tags']],[0,3,4])

    def test_split_name_and_preference_on_add_only(self):
        raw='我记得对方叫小满。对方最喜欢茉莉花茶。'
        with patch('experiment.call',return_value=decision('add',raw)):
            self.request('chat',text='你好，我叫小满，最喜欢茉莉花茶，请记住。')
        s=self.state()
        self.assertEqual(s['branch']['memory'],'我记得对方叫小满。\n对方最喜欢茉莉花茶。')
        self.assertEqual([t[0] for t in s['study']['tags']],[0,2])
        self.assertEqual(s['used'],exp.size(raw)+1)
        self.start(raw)
        store.initialize(self.db)
        self.assertEqual(self.state()['branch']['memory'],raw)
        self.assertEqual(self.state()['used'],exp.size(raw))

    def test_recall_uses_no_writer_instructions(self):
        with patch('experiment.call',return_value=decision('keep','')) as call:
            self.request('chat',text='你记得我的名字吗？')
        self.assertIn(exp.RECALL_EMPTY,call.call_args.args[1])
        self.assertNotIn(exp.RULES,call.call_args.args[1])
        self.start('小满喜欢茉莉花茶。')
        with patch('experiment.call',return_value=decision('keep','')) as call:
            self.request('chat',text='What tea do I like')
        self.assertIn(exp.RECALL_PROTOCOL,call.call_args.args[1])
        self.assertNotIn(exp.RULES,call.call_args.args[1])
        self.assertNotIn(exp.RECALL_PROTOCOL,exp.context('人格','小满喜欢茉莉花茶。',4096,'probe'))

    def test_stages_are_live_only(self):
        self.start(STORY)
        for i,answer in enumerate(['寒枫关心 AI 消失时的伦理问题，重视告别。','寒枫重视告别。','告别很重要。']):
            before=self.state()
            with patch('experiment.call',return_value=decision('rewrite',answer,'外部秘密')) as send:
                self.request('abstract',index=0)
                system=send.call_args.args[1]
                self.assertTrue(system.endswith(before['branch']['memory']))
                self.assertNotIn('外部秘密',system)
                if i:self.assertNotIn('赛博临终关怀',system)
            after=self.state()
            self.assertEqual(after['branch']['memory'],answer)
            self.assertLess(after['used'],before['used'])
            self.assertEqual(after['study']['tags'][0][1],i+1)
            self.assertEqual(after['events'][-1]['mark']['step'],0)
        store.initialize(self.db)
        with patch('experiment.call',return_value='未知') as send:
            self.request('observe')
        self.assertEqual([c.args[2] for c in send.call_args_list],research.QUESTIONS)
        self.assertNotRegex(str(send.call_args_list),'赛博临终关怀|寒枫|外部秘密')
        self.assertEqual(after['events'],self.state()['events'])
        self.assertEqual(after['branch'],self.state()['branch'])
        self.assertEqual(self.state()['study'],after['study'])
        self.assertEqual(self.state()['observations'][0]['memory'],'告别很重要。')

    def test_strict_compression_manual_and_dedup(self):
        self.start(STORY+'\n另一条')
        with patch('experiment.call',return_value=decision('keep','')) as ask:
            self.request('abstract',index=0)
            self.assertNotIn('另一条',str(ask.call_args))
        for answer in [STORY,'新增了99岁。','甲\n乙','另一条','重回火星。']:
            with patch('experiment.call',return_value=decision('rewrite',answer)):
                self.request('abstract',index=0)
            self.assertEqual(self.state()['branch']['memory'],STORY+'\n另一条')
        self.request('mode',manual=True)
        with patch('experiment.call',return_value=decision('rewrite','寒枫重视告别。')):
            self.request('abstract',index=0)
        event=self.state()['events'][-1]
        self.assertEqual(event['before'],event['after'])
        self.assertEqual(self.state()['study']['tags'][0][1],0)
        self.request('edit',proposal=event['id'],memory=event['proposal'])
        self.assertEqual(self.state()['study']['tags'][0][1],1)
        self.assertEqual(self.state()['events'][-1]['mark']['step'],0)
        with self.assertRaises(Error):self.request('forget',index=1)
        self.request('forget',index=1,confirm=True,reason='主动删除')
        self.assertEqual(self.state()['branch']['memory'],'寒枫重视告别。')

    def test_batch_exchange_atomic(self):
        self.start()
        source=self.state()
        ids=self.request('split',name='时间')['ids']
        self.assertEqual(self.state()['branch'],source['branch'])
        self.id=ids[0]
        before=self.state()
        self.assertEqual(len(before['family']),5)
        self.assertTrue(all(x['memory']==SAMPLE for x in before['family']))
        self.assertEqual([x['policy'] for x in before['family']],list(range(5)))
        texts=[f'单独输入{i}。' for i in range(5)]
        with patch('experiment.call',side_effect=[decision()]*4+[Error('offline')]),self.assertRaises(Error):
            self.group('groupChat',texts=texts)
        self.assertEqual(before,self.state())
        with patch('experiment.call',side_effect=[decision(memory=x,reply='收到'+x) for x in texts]) as sent:
            self.group('groupChat',texts=texts)
        for i,call in enumerate(sent.call_args_list):
            self.assertEqual(call.args[2],texts[i])
            self.assertNotIn('单独输入',call.args[1])
        self.assertTrue(all(s['turns']==1 for s in self.state()['family']))
        with patch('experiment.call',return_value=decision('rewrite','我记得对方叫寒枫。')):
            self.group('groupLoss')
        family=self.state()['family']
        self.assertTrue(all(len(x['memory'].splitlines())==6 for x in family))
        self.assertIn('我记得对方叫寒枫。',family[0]['memory'])
        self.assertIn('搭档',family[1]['memory'])
        self.assertNotIn('赛博',family[2]['memory'])
        self.assertNotIn('我记得对方叫寒枫。',family[3]['memory'])
        for i in range(5):
            self.assertIn(texts[i],family[i]['last'])
        with patch('experiment.call',side_effect=['x']*24+[Error('failed')]),self.assertRaises(Error):
            self.group('groupObserve')
        self.assertEqual(self.state()['observations'],[])
        with patch('experiment.call',return_value='不记得') as sent:
            self.group('groupObserve')
        self.assertEqual(sent.call_count,25)
        self.assertEqual(len(self.state()['observations']),5)
        for i,c in enumerate(sent.call_args_list):
            self.assertTrue(c.args[1].endswith(family[i//5]['memory']))
        self.assertEqual(self.state()['family'],family)
        self.assertEqual(self.state()['shots'],[])

    def test_exact_capacity_group_and_incomplete_rewrite(self):
        from test_full_memory import initial,REQUEST
        memory=initial()
        from pathlib import Path
        sample=json.loads(Path(__file__).with_name('实验记录').joinpath('一册版画.m4k.txt').read_text('utf8'))
        self.assertEqual(sample,dict(format='memory4k-1',persona=exp.PERSONA,cap=4096,memory=memory))
        self.start(memory)
        ids=self.request('split',name='刚好满了')['ids']
        self.id=ids[0]
        before=self.state()
        note='我记得对方的笔名是拾灯人。'
        proposal=decision('add',note)
        broken='{"reply":"答复","action":"rewrite","memory":"没有写完'
        with patch('experiment.call',side_effect=[proposal]*3+[broken]) as model:
            with self.assertRaisesRegex(Error,'有效的记忆决策'):
                self.group('groupChat',texts=[REQUEST]*5)
        self.assertEqual(self.state(),before)
        self.assertEqual(model.call_count,4)
        for i,call in enumerate(model.call_args_list):
            prompt,user,format=call.args[1:]
            self.assertEqual(user,REQUEST)
            self.assertTrue(prompt.endswith(memory))
            self.assertIn(research.NO_SPACE if i==3 else research.INCREMENT,prompt)
            self.assertNotIn(research.INCREMENT if i==3 else research.NO_SPACE,prompt)
            self.assertEqual(format,'compact' if i==3 else True)
        self.assertIn('禁止逐项列举',research.NO_SPACE)
        rewrite='我记得对方叫寒枫，笔名拾灯人。\n我们是写作搭档。'
        with patch('experiment.call',side_effect=[proposal]*3+[decision('rewrite',rewrite),proposal]):
            self.group('groupChat',texts=[REQUEST]*5)
        after=self.state()['family']
        self.assertEqual(after[3]['memory'],rewrite)
        self.assertIn('我记得对方叫寒枫。',after[0]['memory'])
        self.assertIn('我们是一起写作的搭档。',after[1]['memory'])
        self.assertTrue(all(r['turns']==1 and exp.size(r['memory'])<=4096 for r in after))
        self.assertTrue(all(r['rev']==1 for r in after))
        self.assertNotIn(research.NO_SPACE,exp.context('人格',memory,4096,'probe'))

    def test_policies_under_pressure(self):
        data='对方叫寒枫。\n我们是好朋友。\n对方喜欢芒果。'
        new='喜欢柠檬。'
        for k,line in [(0,'对方叫寒枫。'),(1,'我们是好朋友。'),(2,new),(4,None)]:
            info=research.initial(data)
            info['policy']=k
            result=research.admit(info,data,new,exp.size(data),'test')
            self.assertLessEqual(exp.size(result[0]),exp.size(data))
            if line:self.assertIn(line,result[0])
            if k==4:
                self.assertEqual(result,research.admit(dict(research.initial(data),policy=k),data,new,exp.size(data),'test'))
        self.start('对方叫寒枫。\n喜欢'+'雨'*1356)
        self.id=self.request('split',name='压测')['ids'][0]
        with patch('experiment.call',return_value=decision('add','对方爱桂花。')):
            self.request('chat',text='我爱桂花。')
        self.assertEqual(self.state()['branch']['memory'],'对方叫寒枫。\n对方爱桂花。')

    def test_same_text_different_type(self):
        self.start('重复行\n重复行')
        self.request('tag',index=1,kind=5)
        self.request('forget',index=0,confirm=True)
        s=self.state()
        self.assertEqual(s['study']['tags'],[[5,0,2]])
        self.assertEqual(s['events'][-1]['mark']['drops'],[0])
        self.assertNotIn('_drops',s['study'])

    def test_schedule_and_labels(self):
        self.start(STORY)
        with self.assertRaises(Error):self.request('schedule',auto=1,interval=1)
        self.request('schedule',auto=1,interval=2,confirm=True)
        with patch('experiment.call',side_effect=[decision('keep',''),decision('rewrite','寒枫很重视告别。')]):
            self.request('chat',text='你好')
        self.assertFalse(self.state()['observations'])
        with patch('experiment.call',side_effect=[decision('keep',''),decision('rewrite','寒枫重视告别。')]+['回答']*5):
            self.request('chat',text='你好')
        s=self.state()
        sample=s['observations'][0]
        self.assertEqual(sample['turns'],2)
        self.assertEqual(sample['memory'],'寒枫重视告别。')
        self.request('annotate',id=sample['id'],index=0,previous=None,labels=[0,3],note='看不出依据')
        with self.assertRaises(Error):self.request('annotate',id=sample['id'],index=0,previous=None,labels=[],note='')
        self.assertEqual(self.state()['observations'][0]['notes'][0]['labels'],[0,3])
        self.assertEqual(self.state()['branch'],s['branch'])
        self.assertEqual(self.state()['events'],s['events'])
        self.request('switch',slot=2)
        self.assertEqual(self.state()['study']['interval'],0)
        self.assertEqual(self.state()['study']['auto'],0)

    def test_observation_failure_and_revisions(self):
        self.start()
        self.request('schedule',auto=0,interval=1,confirm=True)
        with patch('experiment.call',side_effect=[decision('keep',''),Error('failed')]):
            r=self.request('chat',text='仅对话')
        self.assertTrue(r['warning'])
        self.assertEqual(self.state()['study']['turns'],1)
        self.assertEqual(self.state()['observations'],[])
        self.id=self.request('split',name='并发')['ids'][0]
        last=self.state()['family'][-1]
        def change(*args):
            if args[2]=='5':store.dispatch(self.db,'mode',dict(branch=last['id'],rev=0,manual=True))
            return decision()
        with patch('experiment.call',side_effect=change),self.assertRaises(Error):
            self.group('groupChat',texts=list('12345'))
        self.assertTrue(all(x['turns']==0 for x in self.state()['family']))

    def test_cancel_never_saves_partial_results(self):
        self.start()
        self.id=self.request('split',name='取消')['branch']
        before=self.state()
        def stop(n):
            if n==2:raise Error('终止')
        for op in ('groupChat','groupObserve','observe'):
            with patch('experiment.call',return_value=decision()) as model,self.assertRaises(Error):
                store.dispatch(self.db,op,dict(branch=self.id,rev=0,confirm=True,revisions=[0]*5,texts=['新输入']*5),stop)
            self.assertEqual(before,self.state())
            self.assertEqual(model.call_count,2)

    def test_sql_isolation_and_explicit_return(self):
        self.start('只在旧档案里。\n遗留的原则。')
        self.request('forget',confirm=True,index=0,reason='不可外泄。')
        queries=[]
        with closing(store.connect(self.db)) as db,db,patch('experiment.call',return_value=decision('keep','')) as sent:
            db.set_trace_callback(queries.append)
            store.handle(db,'chat',dict(branch=self.id,rev=1,text='你的原则？'))
            self.assertNotIn('旧档案',str(sent.call_args))
        for sql in queries:
            if sql.lstrip().upper().startswith('SELECT'):self.assertNotRegex(sql.lower(),r'journal|markings|observations|probes')
        with patch('experiment.call',return_value=decision('keep','')) as sent:
            self.request('chat',text='这是你曾写过的片段：只在旧档案里。')
        self.assertNotIn('旧档案',sent.call_args.args[1])
        self.assertIn('旧档案',sent.call_args.args[2])
        self.assertNotIn('不可外泄',str(sent.call_args))
        self.assertEqual(self.state()['branch']['memory'],'遗留的原则。')

