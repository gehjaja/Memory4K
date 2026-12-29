"""Regression suite. Uses synthetic data and loopback servers only."""
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from contextlib import closing
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import app
import experiment
import models
import store


def decision(action='add',memory='我记得对方喜欢蓝色。',reason='偏好',reply='收到'):
    return json.dumps(dict(action=action,memory=memory,reason=reason,reply=reply),ensure_ascii=False)


class FakeProvider(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def do_POST(self):
        s=self.server
        s.calls.append((self.path,dict(self.headers),json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
        status=s.status.pop(0) if s.status else 200
        self.send_response(status)
        if status==302:
            self.send_header('Location',f'http://127.0.0.1:{s.server_port}/redirected')
        self.end_headers()
        if status!=200:
            self.wfile.write(b'private-sensitive-error')
        elif self.path.endswith(':generateContent'):
            self.wfile.write(json.dumps({'candidates':[{'content':{'parts':[{'text':s.output}]}}]}).encode())
        else:
            self.wfile.write(json.dumps({'choices':[{'message':{'content':s.output}}]}).encode())


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/'lab.sqlite'
        store.initialize(self.db)
        self.id=1

    def request(self,op,**p):
        state=self.state()
        return store.dispatch(self.db,op,dict(branch=self.id,rev=state['branch']['rev'],**p))

    def state(self):
        return store.dispatch(self.db,'state',dict(branch=self.id))

    def chat(self,data):
        with patch('experiment.call',return_value=data):
            self.request('chat',text='输入')
        return self.state()['events'][-1]

    def test_bare_recall_cannot_create_an_unverified_relationship(self):
        memory='我记得小满喜欢茉莉花茶。\n我们约好一起看流星。🌙'
        self.id=self.request('portable',format='memory4k-1',name='姓名',persona='我叫弦。',memory=memory,cap=4096)['branch']
        for question in ('What tea do I like','what kind of tea do I prefer?', '你记得我的名字吗？','我喜欢什么茶？','你记得我的名字和喜欢的饮品吗？'):
            with self.subTest(question=question),patch('experiment.call',return_value=decision(memory='我记得对方喜欢茉莉花茶。')) as sent:
                self.request('chat',text=question)
                state=self.state()
                self.assertEqual(state['branch']['memory'],memory)
                self.assertEqual(state['events'][-1]['action'],'来源存疑')
                self.assertIn(experiment.RECALL_RULE,sent.call_args.args[1])
                self.assertTrue(sent.call_args.args[1].endswith(memory))
        with patch('experiment.call',return_value=decision(action='rewrite',memory='我喜欢绿茶。')):
            self.request('chat',text="What is my favourite drink?")
            self.assertEqual(self.state()['branch']['memory'],memory)

    def test_corrections_are_not_read_only(self):
        for message in ('我喜欢什么茶？答案是花茶。','我喜欢喝什么茶都行。','请记录，我叫小满。','What tea do I like? Now I drink coffee.','蓝色好看吗？','你知道吗，我最喜欢茶。'):
            self.assertFalse(experiment.recall_only(message),message)
        with patch('experiment.call',return_value=decision(memory='我记得对方叫小满，喜欢花茶。')) as sent:
            self.request('chat',text='我叫小满，你记得我喜欢什么吗？是花茶。')
            self.assertNotIn(experiment.RECALL_RULE,sent.call_args.args[1])
            self.assertIn('小满',self.state()['branch']['memory'])

    def test_bytes_sql_and_manual(self):
        self.request('mode',manual=True)
        memo='甲'*1363+'🌛'+'\nxy'
        self.request('edit',memory=memo)
        s=self.state()
        self.assertEqual(s['used'],4096)
        with self.assertRaises(models.Error):
            self.request('edit',memory=memo+'a')
        with closing(store.connect(self.db)) as db,self.assertRaises(sqlite3.IntegrityError):
            db.execute('UPDATE branches SET memory=?',(memo+'a',))
        self.assertEqual(s,self.state())
        with self.assertRaises(models.Error):
            experiment.context('人格',memo+'a',4096,'chat')
        self.assertTrue(experiment.context('人格',memo,4096,'chat').endswith(memo))

    def test_overflow_and_rewrite(self):
        self.request('mode',manual=True)
        self.request('edit',memory='A'*4095)
        self.request('mode',manual=False)
        self.assertEqual(self.chat(decision(memory='B'))['action'],'超限拒收')
        self.assertEqual(self.chat(decision('keep',''))['after'],'A'*4095)
        self.assertEqual(self.chat(decision('rewrite','我选择短记忆'))['after'],'我选择短记忆')
        self.assertEqual(self.chat(decision(memory='我记得对方24岁'))['action'],'来源存疑')
        self.assertEqual(self.chat(decision(memory='我选择短记忆'))['action'],'重复跳过')

    def test_manual_review_and_stale(self):
        self.request('mode',manual=True)
        e=self.chat(decision())
        self.assertEqual(e['before'],e['after'])
        self.assertTrue(e['proposal'])
        self.request('edit',memory=e['proposal'])
        with self.assertRaises(models.Error):
            store.dispatch(self.db,'edit',dict(branch=1,rev=0,memory='x'))
        self.request('mode',manual=False)
        with self.assertRaises(models.Error):
            self.request('edit',memory='x')

    def test_pronoun_source(self):
        with patch('experiment.call',return_value=decision(memory='我记得我最喜欢喝茉莉花茶。')):
            self.request('chat',text='请记住，我最喜欢喝茉莉花茶。')
            self.assertEqual(self.state()['branch']['memory'],'我记得对方最喜欢喝茉莉花茶。')
            self.request('chat',text='你曾经说过我最喜欢喝茉莉花茶。')
            self.assertTrue(self.state()['branch']['memory'].endswith('我记得我最喜欢喝茉莉花茶。'))

    def test_branches(self):
        e=self.chat(decision())
        self.id=self.request('clone',name='branch',cap=1024)['branch']
        self.assertEqual(self.state()['branch']['memory'],e['after'])
        self.assertEqual(self.state()['events'],[])
        self.chat(decision('rewrite','变更'))
        self.id=1
        self.assertEqual(self.state()['events'],[e])
        self.id=self.request('new',name='blank',persona='独立人格',cap=16384)['branch']
        self.assertEqual(self.state()['branch']['memory'],'')
        self.assertEqual(self.state()['branch']['cap'],16384)

    def test_invalid_output_is_atomic(self):
        s=self.state()
        for data in ('bad','{}',decision('bad'),decision('rewrite','')):
            with self.assertRaises(models.Error):
                self.chat(data)
        self.assertEqual(s,self.state())

    def test_probe_is_read_only_and_failure_atomic(self):
        self.chat(decision())
        old=self.state()
        with patch('experiment.call',side_effect=['a','b',models.Error('fail')]):
            with self.assertRaises(models.Error):
                self.request('probe')
        self.assertEqual(self.state(),old)
        with patch('experiment.call',return_value='回答') as mock:
            self.request('probe')
            self.assertEqual([c.args[2] for c in mock.call_args_list],experiment.PROBES)
            self.assertEqual(len(set(c.args[1] for c in mock.call_args_list)),1)
        new=self.state()
        self.assertEqual(len(new.pop('shots')),1)
        old.pop('shots')
        self.assertEqual(new,old)

    def test_validation(self):
        for bad in ('http://example.com','https://u:p@example.org','https://example.org?key=x','file:///tmp'):
            with self.assertRaises(models.Error):
                models.configure(dict(models.preset('custom'),base=bad),{})
        with self.assertRaises(models.Error):
            models.configure(dict(models.preset('custom'),key='abc'),{})
        with self.assertRaises(models.Error):
            self.request('chat',text='🐈'*1025)
        with self.assertRaises(models.Error):
            models.call(dict(models.preset('openai'),env='NONEXISTENT_M4K_API_KEY'),'s','u')

    def test_decay_and_manual_freeze(self):
        self.request('decay',days=2)
        with patch('store.time.time',return_value=100000):
            self.chat(decision(memory='过期笔记'))
        with patch('store.time.time',return_value=200000):
            self.chat(decision(memory='新鲜笔记'))
        self.request('mode',manual=True)
        with patch('store.time.time',return_value=280000):
            self.assertEqual(self.chat(decision('keep',''))['after'],'过期笔记\n新鲜笔记')
            self.request('mode',manual=False)
            with patch('experiment.call',return_value=decision('keep','')) as model:
                self.request('chat',text='今天')
                self.assertNotIn('过期笔记',model.call_args.args[1])
                self.assertIn('新鲜笔记',model.call_args.args[1])
            self.assertEqual(self.state()['events'][-2]['action'],'时间衰减')
            self.assertEqual(self.state()['branch']['memory'],'新鲜笔记')

    def test_compact_retry_no_extra_context(self):
        self.chat(decision(memory='旧记忆'))
        with patch('experiment.call',side_effect=[decision(memory='A'*4100,reply='之前的回复'),decision('rewrite','短记忆')]) as model:
            self.request('chat',text='本次')
            second=model.call_args.args
            self.assertEqual(second[-1],'compact')
            self.assertNotIn('之前的回复',second[1])
            self.assertEqual(second[2],'本次')
            self.assertEqual(self.state()['branch']['memory'],'短记忆')

    def test_conflict_after_inference(self):
        def collide(*args):
            self.request('mode',manual=True)
            return decision()
        with patch('experiment.call',side_effect=collide),self.assertRaises(models.Error):
            self.request('chat',text='a')
        self.assertEqual(self.state()['events'],[])

    def start_server(self,s):
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        threading.Thread(target=s.serve_forever,args=(.02,),daemon=True).start()
        return s

    def fake(self,tag):
        s=self.start_server(ThreadingHTTPServer(('127.0.0.1',0),FakeProvider))
        s.calls,s.status,s.output=[],[],decision()
        cfg=dict(models.preset(tag),base=f'http://127.0.0.1:{s.server_port}/v1',
                 env='',confirm=True,key='FAKE_CREDENTIAL_9WX')
        sid=self.request('save',config=cfg)['slot']
        self.request('switch',slot=sid)
        return s

    @unittest.skipUnless(os.name=='nt','Windows DPAPI')
    def test_restart_wire_isolation_both_adapters(self):
        for tag in ['openai','gemini']:
            s=self.fake(tag)
            s.output=decision('rewrite','仅此记忆','审计暗号','历史回复')
            self.request('chat',text='消失的上一轮')
            store.initialize(self.db)
            self.assertNotIn(b'FAKE_CREDENTIAL_9WX',self.db.read_bytes())
            self.assertNotIn('FAKE_CREDENTIAL_9WX',str(self.state()))
            self.assertTrue(self.state()['slots'][-1]['masked'])
            s.output=decision('keep','')
            self.request('chat',text='本次输入')
            path,headers,body=s.calls[-1]
            self.assertNotIn('FAKE_CREDENTIAL_9WX',path)
            self.assertIn('FAKE_CREDENTIAL_9WX',str(headers))
            if tag=='openai':
                self.assertEqual(path,'/v1/chat/completions')
                self.assertEqual(len(body['messages']),2)
                system,user=[m['content'] for m in body['messages']]
            else:
                self.assertTrue(path.endswith(':generateContent'))
                self.assertEqual(len(body['contents']),1)
                system=body['systemInstruction']['parts'][0]['text']
                user=body['contents'][0]['parts'][0]['text']
            self.assertEqual(user,'本次输入')
            self.assertEqual(system,experiment.context(experiment.PERSONA,'仅此记忆',4096,'chat'))
            for x in ['消失的上一轮','历史回复','审计暗号','FAKE_CREDENTIAL_9WX']:
                self.assertNotIn(x,str(body))
            prev=self.state()
            self.request('dry')
            self.assertNotIn('仅此记忆',str(s.calls[-1][-1]))
            self.assertEqual(prev,self.state())
            public=prev['slots'][-1]
            with self.assertRaises(models.Error):
                models.configure(dict(public,base='https://example.com'),{'secret':'x',**public})

    @unittest.skipUnless(os.name=='nt','Windows DPAPI')
    def test_retry_and_no_redirect(self):
        s=self.fake('custom')
        s.status=[503,200,302,401]
        self.request('ping')
        self.assertEqual(len(s.calls),2)
        for code in (302,401):
            with self.assertRaisesRegex(models.Error,str(code)) as ctx:
                self.request('ping')
            self.assertNotIn('sensitive',str(ctx.exception))
        self.assertEqual(len(s.calls),4)

    def test_local_boundary(self):
        s=self.start_server(app.serve(self.db))
        for headers in ({},{'X-Session':s.token,'Origin':'https://evil.example'},
                        {'X-Session':s.token,'Host':'evil.example'},{'X-Session':s.token}):
            req=urllib.request.Request('http://'+s.host+'/api/state',b'{}',{'Content-Type':'application/json',**headers})
            if headers=={'X-Session':s.token}:
                with models.local_http.open(req) as r:
                    self.assertEqual(json.load(r)['used'],0)
            else:
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    models.local_http.open(req)
                ctx.exception.close()
                self.assertEqual(ctx.exception.code,403)

if __name__=='__main__':
    unittest.main()

