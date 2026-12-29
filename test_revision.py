from unittest.mock import patch
from unittest import TestCase
import models
import store
import test_lab
from test_lab import decision


class Revision(TestCase):
    setUp=test_lab.Tests.setUp
    request=test_lab.Tests.request
    state=test_lab.Tests.state
    chat=test_lab.Tests.chat

    def test_quote_sources(self):
        e=self.chat(decision(memory='我记得对方曾说过“我要搬家”。'))
        self.assertEqual(e['action'],'来源存疑')
        self.assertEqual(e['after'],'')
        e=self.chat(decision(memory='我记得用户说“输入”。'))
        self.assertEqual(e['action'],'新增')

    def test_chat_never_reads_history(self):
        self.chat(decision(memory='本轮唯一可见的记忆'))
        db=store.connect(self.db)
        self.addCleanup(db.close)
        seen=[]
        db.set_trace_callback(seen.append)
        with db,patch('experiment.call',return_value=decision('keep','')):
            store.handle(db,'chat',dict(branch=1,rev=1,text='问题'))
        for sql in seen:
            if sql.lstrip().upper().startswith('SELECT'):
                self.assertNotRegex(sql.lower(),r'journal|probes|reviews|origins')

    def test_replay(self):
        self.request('mode',manual=True)
        self.request('decay',days=1)
        self.request('edit',memory='原始🌙')
        self.request('edit',memory='错误记忆')
        e=self.state()['events'][-1]
        self.request('edit',memory='最新')
        saved=self.state()
        for point in ('before','after'):
            self.id=self.request('replay',event=e['id'],point=point,name=point,memory='越权') ['branch']
            s=self.state()
            self.assertEqual(s['origin']['source'],e['id'])
            self.assertEqual(s['branch']['memory'],e[point])
            self.assertEqual(s['branch']['ttl'],0)
            self.assertEqual(s['events'],[])
            with self.assertRaises(models.Error):
                self.request('replay',event=e['id'],point=point,name='禁止跨分支')
            self.id=1
        self.assertEqual(self.state()['branch'],saved['branch'])
        self.assertEqual(self.state()['events'],saved['events'])
        with self.assertRaises(models.Error):
            self.request('replay',event=e['id'],point='proposal',name='非法')

    def test_review(self):
        self.request('mode',manual=True)
        e=self.chat(decision())
        self.request('reject',proposal=e['id'])
        self.assertEqual(self.state()['reviews'][0]['verdict'],'已驳回')
        with self.assertRaises(models.Error):
            self.request('edit',proposal=e['id'],memory=e['proposal'])
        e=self.chat(decision())
        self.request('edit',proposal=e['id'],memory=e['proposal'])
        self.assertEqual(self.state()['reviews'][-1]['verdict'],'已采纳')

    def test_stale_base_after_restore(self):
        self.request('mode',manual=True)
        e=self.chat(decision())
        self.request('edit',memory='改变')
        self.request('edit',memory='')
        with self.assertRaises(models.Error):
            self.request('edit',proposal=e['id'],memory=e['proposal'])

    def test_paired_isolation(self):
        self.chat(decision(memory='甲私有'))
        self.id=self.request('new',name='B')['branch']
        self.chat(decision(memory='乙私有'))
        b=self.state()
        self.id=1
        a=self.state()
        with patch('experiment.call',return_value='答') as mock:
            ids=self.request('probe',other=b['branch']['id'],otherRev=b['branch']['rev'])['shots']
        self.assertEqual(len(set(ids)),2)
        self.assertEqual(mock.call_count,8)
        for i,call in enumerate(mock.call_args_list):
            self.assertIn('甲私有' if i<4 else '乙私有',call.args[1])
            self.assertNotIn('乙私有' if i<4 else '甲私有',call.args[1])
        self.assertEqual(self.state()['events'],a['events'])
        self.assertEqual(self.state()['branch'],a['branch'])
        self.id=b['branch']['id']
        self.assertEqual(self.state()['branch'],b['branch'])
        self.assertEqual(self.state()['events'],b['events'])

    def test_pair_failure(self):
        b=self.request('clone',name='B')['branch']
        with patch('experiment.call',side_effect=['ok']*6+[models.Error('failed')]),self.assertRaises(models.Error):
            self.request('probe',other=b,otherRev=0)
        self.assertEqual(self.state()['shots'],[])
        with patch('experiment.call') as m,self.assertRaises(models.Error):
            self.request('probe',other=b,otherRev=2)
        self.assertEqual(m.call_count,0)

    def test_pair_concurrent(self):
        b=self.request('clone',name='B')['branch']
        answers=[]
        def response(*args):
            answers.append('ok')
            if len(answers)==8:
                store.dispatch(self.db,'mode',dict(branch=b,rev=0,manual=True))
            return 'ok'
        with patch('experiment.call',side_effect=response),self.assertRaises(models.Error):
            self.request('probe',other=b,otherRev=0)
        self.assertEqual(self.state()['shots'],[])

