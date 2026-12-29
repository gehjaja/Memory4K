"""Exercise two independent application processes with one temporary archive."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request
from contextlib import contextmanager
from models import local_http, ROOT

@contextmanager
def instance(db):
    proc=subprocess.Popen([sys.executable,'-X','utf8',str(ROOT/'app.py'),'--db',str(db),
                          '--no-browser','--port','0'],stdout=subprocess.PIPE,encoding='utf8')
    try:
        url=re.search(r'http://[^ ]+',proc.stdout.readline()).group()
        with local_http.open(url,timeout=5) as res:
            token=re.search(r'name="session" content="([^"]+)"',res.read().decode()).group(1)
        def api(op,**params):
            req=urllib.request.Request(url+'api/'+op,json.dumps(params).encode(),
                                      {'Content-Type':'application/json','X-Session':token})
            with local_http.open(req,timeout=150) as res:
                return json.load(res)
        yield api
        api('quit')
        assert proc.wait(10)==0
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait()
        proc.stdout.close()

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        db=Path(d)/'roundtrip.sqlite'
        with instance(db) as ask:
            cfg=ask('template',tag='custom')
            cfg.update(key='synthetic-only',confirm=True)
            sid=ask('save',config=cfg,rev=0)['slot']
            ask('chat',text='你好，我叫小满，最喜欢茉莉花茶，请记住。',rev=0)
            s=ask('state')
            print('before',s['branch']['memory'],flush=True)
            assert '小满' in s['branch']['memory']
            if s['branch']['memory'].startswith('我记得对方叫小满。') and '对方最喜欢茉莉花茶。' in s['branch']['memory']:
                assert [row[0] for row in s['study']['tags']]==[0,2]
        with instance(db) as ask:
            fresh=ask('state')
            assert fresh==s and 'synthetic-only' not in str(fresh) and fresh['slots'][-1]['masked']
            ask('chat',text='你记得我的名字和喜欢的饮品吗？',rev=1)
            answer=ask('state')['events'][-1]['reply']
            print('after',answer,flush=True)
            assert '小满' in answer and '茉莉' in answer
        print('PASS restart and masked configuration')
    
