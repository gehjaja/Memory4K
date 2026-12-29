"""Verify the signed app via the dedicated 720 × 1560 Android emulator. Uses only a synthetic branch."""
import time
from device_ui import shell, launch, labels, screen, tap


def wait_for(part, timeout=60):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        names=labels()
        if any(part in name for name in names):
            return names
    raise RuntimeError('missing '+part+' in '+str([s[:24] for s in names if '|' not in s]))


def scroll_to(text):
    for i in range(5):
        visible=labels()
        if text in visible and 230<int(visible[text][1])<1335:
            shell('input','tap',*visible[text])
            return
        shell('input','swipe','390','1020','390','470','360')
    raise RuntimeError('missing '+text+' in '+str([s[:24] for s in visible if '|' not in s]))


def verify():
    assert shell('getprop','ro.kernel.qemu')=='1'
    launch()
    assert '发送' in labels()
    tap('遗忘')
    wait_for('告别样本')
    tap('告别样本')
    tap('创建样本')
    wait_for('169')
    screen('v2-sample')
    tap('行为测试')
    tap('情境三问')
    wait_for('运行三问')
    screen('v2-transfer')
    tap('固定五问')
    tap('运行五问')
    tap('停止本组')
    wait_for('已停止',200)
    print('PASS actual Android WebView stopped the batch',flush=True)
    tap('记忆抽象')
    scroll_to('忘记这条')
    tap('确认遗忘')
    shell('input','swipe','360','500','360','1190','280')
    tap('遗忘档案馆')
    wait_for('赛博临终关怀')
    screen('v2-archive')
    scroll_to('交还给它')
    text='|'.join(labels())
    assert '临终关怀' in text and '放入输入框' in text
    screen('v2-preview')
    tap('放入输入框')
    wait_for('过去的自己')
    print('PASS archive and return draft, no chat submitted',flush=True)
    launch()
    tap('遗忘')
    tap('遗忘档案馆')
    wait_for('赛博临终关怀')
    tap('人格分叉')
    tap('新建五路分叉')
    scroll_to('创建五个独立分支')
    wait_for('已对齐')
    screen('v2-group')
    tap('五路行为测试')
    wait_for('确认五路行为测试')
    # WebView exposes only the select label when collapsed. Inspect its native options.
    base=labels()['行为题组']
    shell('input','tap','370',str(int(base[1])+60))
    options=wait_for('共 25 次')
    assert '情境三问 · 共 15 次' in options and '固定五问 · 共 25 次' in options
    tap('情境三问 · 共 15 次')
    tap('关闭')
    print('PASS restart, archive still available and five-way branch controls',flush=True)


if __name__=='__main__':verify()
