"""Post-upgrade checks for our dedicated AVD after the two-way UI test."""
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as et
from lan_android import device,mobile

PACKAGE='cn.memory4k.lab'
OUT=mobile/'build'/'device'
OUT.mkdir(parents=True,exist_ok=True)

def shell(*args):
    return device('shell',*args).strip()

def screen(filename):
    png=subprocess.check_output([str(mobile/'tools/platform-tools/adb.exe'),'-P','5049','-s','emulator-5574','exec-out','screencap','-p'],timeout=30)
    assert png.startswith(b'\x89PNG')
    (OUT/(filename+'.png')).write_bytes(png)

def labels():
    time.sleep(.45)
    for attempt in range(4):
        try:
            file='/sdcard/layout-check-'+str(time.time_ns())+'.xml'
            shell('uiautomator','dump',file)
            root=et.fromstring(shell('cat',file))
            break
        except (RuntimeError,et.ParseError):
            if attempt==3:raise
            time.sleep(.65)
    found={}
    for node in root.iter('node'):
        title=node.get('text') or node.get('content-desc') or ''
        if not title:continue
        l,t,r,b=map(int,re.findall(r'-?\d+',node.get('bounds')))
        if r<=l or b<=t:continue
        found.setdefault(title,(str((l+r)//2),str((t+b)//2)))
    return found

def tap(text):
    for i in range(3):
        visible=labels()
        if text in visible:
            shell('input','tap',*visible[text])
            return
    raise RuntimeError('missing '+text+' in '+str([s[:20] for s in visible if '|' not in s]))

def launch():
    shell('am','force-stop',PACKAGE)
    shell('am','start','-W','-n',PACKAGE+'/.Main')
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        ready=labels()
        if '查看记忆' in ready and ('发送' in ready or '连接模型' in ready):return
    raise RuntimeError('WebView not ready after launch')

def verify():
    assert shell('getprop','ro.kernel.qemu')=='1'
    launch()
    home=labels()
    assert any('记忆  71 / 4096 B' in x or '记忆 71 / 4096 B' in x for x in home) or '查看记忆' in home
    assert '导入离线模型' not in home and '局域网直传' in home
    screen('v2-home')
    tap('记忆')
    result='|'.join(labels())
    assert all(word in result for word in ('71','4096 B','小满喜欢茉莉花茶','我们约好一起看流星','局域网直传创建独立分支'))
    screen('archive')
    print('PASS archive and local model after update and cold start',flush=True)
    tap('对话')
    rotation=shell('wm','user-rotation')
    try:
        shell('wm','user-rotation','lock','1')
        time.sleep(1.4)
        home=labels()
        screen('landscape')
        assert all(t in home for t in ['局域网直传','API 配置','回放','探针','记忆','对话','发送','遗忘'])
        assert int(home['局域网直传'][0])>720
        tap('局域网直传')
        assert '扫描二维码' in labels()
        tap('关闭')
        print('PASS landscape toolbar, navigation and transfer entry',flush=True)
    finally:
        if 'lock' in rotation.lower():
            m=re.search(r'[0-3]',rotation)
            shell('wm','user-rotation','lock',m.group() if m else '0')
        else:
            shell('wm','user-rotation','free')
    time.sleep(1.2)
    tap('回放')
    items=labels()
    assert any('导入记忆' in x for x in items)
    screen('history')
    tap('探针')
    assert '运行快照' in labels()
    tap('对话')
    tap('使用说明')
    tap('开源许可')
    assert any('llama.cpp' in x for x in labels())
    tap('关闭')
    print('PASS Android history, probe controls and bundled licenses',flush=True)


if __name__=='__main__':verify()
