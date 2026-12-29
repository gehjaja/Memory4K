"""Load the shipped 4096-byte episode on an isolated AVD via the Android document picker."""
import json
import time
from device_ui import shell,launch,labels,screen,tap,device,mobile
from research_ui import wait_for


def verify():
    assert shell('getprop','ro.kernel.qemu')=='1'
    path=mobile.parent/'实验记录/一册版画.m4k.txt'
    item=json.loads(path.read_text('utf8'))
    assert set(item)=={'format','persona','memory','cap'} and len(item['memory'].encode('utf8'))==4096
    name='art'+str(time.time_ns())[-6:]+'.m4k.txt'
    remote='/sdcard/Download/'+name
    device('push',str(path),remote)
    shell('am','broadcast','-a','android.intent.action.MEDIA_SCANNER_SCAN_FILE','-d','file://'+remote)
    launch()
    tap('分支')
    tap('导入记忆文件')
    # Wait for Android DocumentsUI to finish listing thumbnails.
    time.sleep(2)
    for attempt in range(3):
        try:
            files=wait_for(name,30)
            break
        except RuntimeError:
            if attempt==2:raise
            time.sleep(1)
    # The picker also exposes "Preview the file <name>" for a separate button.
    assert name in files
    shell('input','tap',*files[name])
    wait_for('确认导入记忆',30)
    text=' '.join(labels())
    assert '4096 / 4096 B' in text and '我记得对方叫寒枫' in text
    screen('full-preview')
    for _ in range(8):
        point=labels().get('创建独立分支')
        if point and 100<int(point[1])<1420:
            shell('input','tap',*point)
            break
        shell('input','swipe','380','1220','380','320','320')
    else:raise AssertionError('missing create button below full preview')
    wait_for('查看记忆')
    tap('记忆')
    text=' '.join(labels())
    assert '4096' in text and '我记得对方叫寒枫' in text and '写作的搭档' in text
    launch()
    tap('遗忘')
    wait_for('告别样本')
    text=' '.join(labels())
    assert '4096' in text
    screen('full-memory')
    print('PASS actual Android picker, 4096 B sample, new branch and cold restart')


if __name__=='__main__':verify()
