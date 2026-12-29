"""Integration for our own isolated emulator. No desktop data or cloud API used."""
import os
import sys
import subprocess
import tempfile
import time
from pathlib import Path

mobile=Path(__file__).resolve().parents[1]
root=mobile.parent
sys.path[:0]=[str(root),str(root/'lan_packages')]
import lan
import qrcode
import store

def device(*args):
    r=subprocess.run([str(mobile/'tools/platform-tools/adb.exe'),'-P','5049','-s','emulator-5574',*args],
                     capture_output=True,timeout=420)
    if r.returncode:raise RuntimeError(r.stderr.decode('utf8','replace'))
    return r.stdout.decode('utf8','replace')

def main(ip,modes):
    assert ip in lan.addresses()
    with tempfile.TemporaryDirectory() as d:
        db=Path(d)/'test.db'
        store.initialize(db)
        branch=store.dispatch(db,'new',dict(rev=0,name='LAN实验',persona='测试电脑'))['branch']
        store.dispatch(db,'mode',dict(rev=0,branch=branch,manual=True))
        store.dispatch(db,'edit',dict(rev=1,branch=branch,memory='电脑记忆🌙',reason='NEVER_SEND'))
        pairing=lan.Pairing(db)
        file=Path(d)/'qr.png'
        remote='/sdcard/Android/data/cn.memory4k.lab/files'
        device('shell','mkdir','-p',remote)
        for mode in modes:
            t=time.monotonic()
            print('begin',mode,flush=True)
            try:
                reply=pairing.handle('lanStart',dict(ip=ip,mode=mode,branch=branch,rev=2))
                qrcode.make(reply['code']).save(str(file))
                device('push',str(file),remote+'/code.png')
                out=device('shell','am','instrument','-w','cn.memory4k.lab.tests/cn.memory4k.lab.LanChecks')
                print(out,flush=True)
                status=pairing.handle('lanStatus',dict(id=reply['id']))
                print(status['status'],round(time.monotonic()-t,1),'s',flush=True)
                assert 'PASS Android LAN '+mode in out and status['status']=='done'
                if mode=='receive':
                    assert status['payload']==dict(format='memory4k-1',persona='测试安卓',memory='手机回传🌱',cap=4096)
                assert store.dispatch(db,'state',dict(branch=branch))['branch']['memory']=='电脑记忆🌙'
            finally:
                pairing.stop()
if __name__=='__main__':
    main(sys.argv[1],sys.argv[2:] or ['send','receive','model'])

