"""Explicit desktop runtime downloads, separate from the experiments."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile

from models import RUNTIME, Error, engine

BASE=RUNTIME
EXTERNAL_MODEL=None
MODEL_URL='https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf?download=true'
ARTIFACTS={
 'qwen3.gguf':(MODEL_URL,'3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597',2497281120),
 'llama':('https://github.com/ggml-org/llama.cpp/releases/download/b8100/llama-b8100-bin-win-cpu-x64.zip','5e341b8f855e62ca740b397ed162ccf4e4e1f3a6126415d65a6bc68dc39afc73',0),
 'vulkan':('https://github.com/ggml-org/llama.cpp/releases/download/b8100/llama-b8100-bin-win-vulkan-x64.zip','b7f67850a2411ab4be17e469f4e0779ffb12cd5edc1e14da1a63f5e7064072ba',47670294)
}


def installed(name):
    path=EXTERNAL_MODEL if name=='qwen3.gguf' and EXTERNAL_MODEL else BASE/name
    if name=='qwen3.gguf':
        return path.is_file() and path.stat().st_size==ARTIFACTS[name][2]
    return (path/'llama-server.exe').is_file()


class Setup:
    def __init__(self,db):
        self.settings=Path(str(db)+'.device.json')
        try:
            self.gpu=json.loads(self.settings.read_text('utf8'))['gpu'] is True
        except (OSError,ValueError,KeyError,TypeError):
            self.gpu=False
        self.lock=threading.Lock()
        self.cancel=threading.Event()
        self.worker=None
        self.pending=False
        self.message=''
        self.progress=0
        engine.gpu=self.gpu

    def status(self):
        return dict(external=bool(EXTERNAL_MODEL),model=installed('qwen3.gguf'),cpu=installed('llama'),vulkan=installed('vulkan'),
                    gpu=self.gpu,active=engine.active(),pending=self.pending,
                    message=self.message,progress=self.progress)

    def handle(self,op,p):
        with self.lock:
            if op=='localStatus':return self.status()
            if op=='localCancel':
                self.cancel.set()
                return self.status()
            if op!='localApply' or type(p.get('gpu'))!=bool:raise Error('请选择推理方式')
            if self.pending:raise Error('正在准备本地模型')
            if EXTERNAL_MODEL and not installed('qwen3.gguf'):raise Error('旧版模型已移动，请关闭本地服务并重新打开。')
            gpu=p['gpu']
            missing=[n for n in ('vulkan' if gpu else 'llama','qwen3.gguf') if not installed(n)]
            if missing and p.get('download') is not True:raise Error('下载前需要确认')
            self.cancel.clear()
            self.pending=True
            self.progress=0
            self.message='正在准备…'
            self.worker=threading.Thread(target=self.prepare,args=(gpu,missing),daemon=True)
            self.worker.start()
            return self.status()

    def close(self):
        with self.lock:
            self.cancel.set()
            if self.worker:self.worker.join(timeout=3)

    def check(self):
        if self.cancel.is_set():raise Error('已取消，未切换推理模式。')

    def fetch(self,name):
        url,expected,length=ARTIFACTS[name]
        target=BASE/name
        if target.exists():raise Error('已有文件不完整，请先移走 runtime/'+name+'，原文件已保留。')
        if shutil.disk_usage(BASE).free<length+250000000:raise Error('磁盘空间不足，请清理空间后重试。')
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            part=Path(tmp)/'download'
            self.message='下载 '+('Qwen 3 · 2.50 GB' if name=='qwen3.gguf' else 'GPU 组件' if name=='vulkan' else 'CPU 组件')
            self.progress=0
            curl=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/curl.exe'
            with subprocess.Popen([str(curl),'-q','-fsSL','--proto','=https','--proto-redir','=https',
                    '--connect-timeout','20','--speed-time','60','--speed-limit','100','--retry','2',
                    '--max-filesize',str(length or 150000000),'-o',str(part),url],
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                while proc.poll() is None:
                    if self.cancel.wait(.25):
                        proc.terminate()
                        self.check()
                    if length and part.exists():self.progress=min(99,int(100*part.stat().st_size/length))
                if proc.returncode:raise Error('下载失败，请检查网络、磁盘和 Windows curl 后重试。')
            self.message='正在校验 SHA-256…'
            h=hashlib.sha256()
            with part.open('rb') as f:
                while chunk:=f.read(1048576):
                    self.check()
                    h.update(chunk)
            if h.hexdigest()!=expected:raise Error('文件校验不通过，已拒绝安装。')
            self.check()
            if name=='qwen3.gguf':
                part.rename(target)
            else:
                folder=Path(tmp)/'unpacked'
                with zipfile.ZipFile(part) as archive:archive.extractall(folder)
                if not (folder/'llama-server.exe').is_file():raise Error('推理组件缺少可执行文件。')
                self.check()
                folder.rename(target)

    def prepare(self,gpu,missing):
        try:
            BASE.mkdir(exist_ok=True)
            for name in missing:
                self.check()
                self.fetch(name)
            self.check()
            self.message='正在验证 GPU 实际加载…' if gpu else '正在切换至 CPU…'
            with engine.lock:
                self.check()
                engine.stop()
                engine.gpu=gpu
                try:
                    if gpu:engine.start()
                    self.check()
                    tmp=self.settings.with_suffix('.tmp')
                    tmp.write_text(json.dumps(dict(gpu=gpu)),'utf8')
                    tmp.replace(self.settings)
                except Exception:
                    engine.stop()
                    engine.gpu=self.gpu
                    raise
                self.gpu=gpu
            self.progress=100
            self.message='准备完成。可在 API 配置中运行 Ping 或 Dry-run。'
        except Error as exc:self.message=str(exc)
        except Exception:self.message='本地组件准备失败，请检查文件权限、可用空间和显卡驱动。'
        finally:self.pending=False

