import tempfile
import unittest
import threading
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from unittest.mock import patch
import socket
import ssl
import hashlib
import http.client
from urllib.parse import urlsplit

import lan
import store
from models import Error


class LocalLinkTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/'demo.db'
        store.initialize(self.db)
        self.manager=lan.Pairing(self.db)
        self.addCleanup(self.manager.stop)
        guard=patch('lan.addresses',return_value=['127.0.0.1'])
        guard.start()
        self.addCleanup(guard.stop)
        self.payload=dict(format='memory4k-1',memory='我喜欢云☁️',persona='测试',cap=4096)

    def start(self,mode='send'):
        payload=self.manager.handle('lanStart',dict(ip='127.0.0.1',mode=mode,branch=1,rev=0))
        self.id=payload['id']
        mark,kind,self.host,port,self.pin,self.token=payload['code'].split('|')
        self.assertEqual(mark,'M4K1')
        self.assertEqual(mode,kind)
        self.port=int(port)
        self.assertTrue(len(payload['qr'])>20)
        self.addCleanup(self.manager.link.thread.join,1.0)
        self.addCleanup(self.manager.link.close)

    def req(self,path='/v1',token=None,body=None):
        peer_cert=ssl.get_server_certificate((self.host,self.port))
        self.assertEqual(hashlib.sha256(ssl.PEM_cert_to_DER_cert(peer_cert)).hexdigest(),self.pin)
        ctx=ssl.create_default_context(cadata=peer_cert)
        conn=http.client.HTTPSConnection(self.host,self.port,timeout=5,context=ctx)
        try:
            conn.request('GET' if body is None else 'POST',path,body=body,headers={'Authorization':'Bearer '+(token or self.token)})
            r=conn.getresponse()
            return r.status,r.read()
        finally:
            conn.close()

    def test_no_api_and_wrong_token(self):
        self.start()
        for path in ('/','/api/state','/v1?secret=oops','/runtime/qwen3.gguf'):
            self.assertEqual(self.req(path)[0],403)
        self.assertEqual(self.req(token='wrong')[0],403)
        code,raw=self.req()
        self.assertEqual(code,200)
        self.assertEqual(set(json.loads(raw)),{'memory','cap','format','persona'})
        self.manager.link.thread.join(2)
        self.assertFalse(self.manager.link.thread.is_alive())
        with self.assertRaises(OSError):
            socket.create_connection((self.host,self.port),timeout=1).close()

    def test_one_use_during_simultaneous_confirmation(self):
        self.start()
        ctx=ssl.create_default_context(cadata=ssl.get_server_certificate((self.host,self.port)))
        ready=threading.Barrier(2,timeout=5)
        def fetch(_):
            conn=http.client.HTTPSConnection(self.host,self.port,timeout=5,context=ctx)
            try:
                conn.connect()
                ready.wait()
                conn.request('GET','/v1',headers={'Authorization':'Bearer '+self.token})
                r=conn.getresponse()
                return r.status,r.read()
            finally:
                conn.close()
        with ThreadPoolExecutor(max_workers=2) as workers:
            results=list(workers.map(fetch,range(2)))
        self.assertEqual(sorted(status for status,data in results),[200,410])
        self.assertEqual(sum(b'memory4k-1' in data for status,data in results),1)

    def test_unexpected_upload_does_not_reach_archive(self):
        self.start('receive')
        before=store.dispatch(self.db,'state',{})
        with self.assertRaises((http.client.RemoteDisconnected,ConnectionError,ssl.SSLError)):
            self.req(body=json.dumps(dict(self.payload,logs=['never accepted'])).encode())
        self.assertTrue(self.manager.link.finished.wait(2))
        status=self.manager.handle('lanStatus',dict(id=self.id))
        self.assertEqual(status['status'],'failed')
        self.assertNotIn('payload',status)
        self.assertEqual(store.dispatch(self.db,'state',{}),before)

    def test_import_explicit_only(self):
        self.start('receive')
        old=store.dispatch(self.db,'state',{})
        self.assertEqual(self.req(body=json.dumps(self.payload).encode()),(200,b'OK'))
        self.manager.link.finished.wait(2)
        status=self.manager.handle('lanStatus',dict(id=self.id))
        self.assertEqual(status['payload'],self.payload)
        self.assertEqual(store.dispatch(self.db,'state',{}),old)
        p=dict(self.payload,branch=1,name='imported',rev=0,via='lan')
        result=store.dispatch(self.db,'portable',p)
        s=store.dispatch(self.db,'state',result)
        self.assertEqual(s['branch']['memory'],self.payload['memory'])
        self.assertEqual(len(s['events']),1)
        self.assertEqual(s['events'][0]['input'],'')
        self.assertIn('局域网直传',s['events'][0]['reason'])
        self.assertEqual(store.dispatch(self.db,'state',{})['branch'],old['branch'])

    def test_invalid_payload(self):
        for data in (dict(self.payload,secret='s'),dict(self.payload,cap=4600),dict(self.payload,memory='茶'*1366),dict(self.payload,persona='')):
            with self.assertRaises(Error):lan.validate(data)
        with self.assertRaises(Error):self.manager.handle('lanStart',dict(ip='0.0.0.0',mode='receive'))

    def test_installer_is_separate_and_static(self):
        sample=self.db.parent/'sample.apk'
        original=b'Test package only'
        sample.write_bytes(original)
        digest=hashlib.sha256(original).hexdigest()
        sample.with_suffix('.apk.sha256').write_text(digest+'\n','ascii')
        with patch('lan.APK',sample):
            self.assertTrue(self.manager.handle('lanOptions',{})['apk'])
            data=self.manager.handle('lanStart',dict(ip='127.0.0.1',mode='apk'))
            self.assertEqual(data['digest'],digest)
            u=urlsplit(data['code'])
            def req(method,path,host=u.netloc):
                c=http.client.HTTPConnection(u.hostname,u.port,timeout=2)
                try:
                    c.request(method,path,headers={'Host':host})
                    r=c.getresponse()
                    return r.status,r.getheader('Content-Type'),r.read()
                finally:
                    c.close()
            for path in ('/','/v1','/api/state',u.path+'../data',u.path+'sample.apk?bad'):
                self.assertEqual(req('GET',path)[0],404)
            self.assertEqual(req('GET',u.path,'example.invalid')[0],404)
            self.assertEqual(req('POST',u.path)[0],501)
            self.assertIn(b'sample.apk',req('GET',u.path)[2])
            self.assertEqual(req('HEAD',u.path+sample.name)[2],b'')
            sample.write_bytes(b'tampered content')
            self.assertFalse(self.manager.handle('lanOptions',{})['apk'])
            self.assertEqual(req('GET',u.path+sample.name),(200,'application/vnd.android.package-archive',original))
            self.manager.link.thread.join(1.5)
            self.assertEqual(self.manager.link.status,'done')
            self.assertFalse(self.manager.link.thread.is_alive())
            with self.assertRaises(Error):
                self.manager.handle('lanStart',dict(ip='127.0.0.1',mode='apk'))

    def test_expiry_and_close(self):
        with patch('lan.LINK_SECONDS',.2):
            self.start()
        self.manager.link.thread.join(2)
        self.assertEqual(self.manager.link.status,'expired')
        self.start()
        old_id=self.id
        self.manager.handle('lanClose',dict(id=old_id))
        with self.assertRaises(Error):self.manager.handle('lanStatus',dict(id=old_id))
        self.start()
        self.assertNotEqual(self.id,old_id)
        with self.assertRaises(Error):self.manager.handle('lanClose',dict(id=old_id))


if __name__=='__main__':
    unittest.main()

