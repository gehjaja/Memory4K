"""Installed edition. A per-user profile, separate from both program and portable files."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time
from contextlib import closing
import models

ROOT=models.ROOT
NAME=(ROOT/'profile.txt').read_text('ascii').strip()
HOME=Path(os.environ['LOCALAPPDATA'])/NAME
DB=HOME/'data/lab.sqlite3'
BASE=models.RUNTIME=HOME/'runtime'
WEIGHT=models.MODEL_PATH=BASE/'qwen3.gguf'
LINK=BASE/'portable.json'
PORT=HOME/'running.port'
import local_setup


def sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as f:
        while chunk:=f.read(1048576):
            digest.update(chunk)
    return digest.hexdigest()


def import_runtime(portable):
    source=portable/'runtime'
    weight=source/'qwen3.gguf'
    _,expected,size=local_setup.ARTIFACTS['qwen3.gguf']
    if weight.stat().st_size!=size or sha(weight)!=expected:
        raise ValueError('model checksum')
    BASE.mkdir(parents=True,exist_ok=True)
    if not WEIGHT.exists():
        LINK.write_text(json.dumps(str(weight.resolve())),'utf8')
    # Never execute binaries found alongside a user-selected archive.
    # Only copy the exact files pinned at build time to an empty directory.
    for kind,files in json.loads((ROOT/'components.json').read_text('ascii')).items():
        if (BASE/kind).exists() or not (source/kind).is_dir():continue
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            staged=Path(tmp)/kind
            staged.mkdir()
            for name,digest in files.items():
                src=source/kind/name
                if not src.is_file():break
                dst=staged/name
                shutil.copyfile(src,dst)
                if sha(dst)!=digest:break
            else:
                staged.rename(BASE/kind)


def import_archive(portable):
    old=portable/'data/lab.sqlite3'
    if DB.exists():return
    DB.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DB.parent) as tmp:
        dest=Path(tmp)/'lab.sqlite3'
        with closing(sqlite3.connect(old.resolve().as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(dest)) as out:
            src.backup(out)
            if out.execute('pragma quick_check').fetchone()!=('ok',):raise ValueError('database')
            out.execute('SELECT memory, persona FROM branches LIMIT 1')
            out.execute('SELECT config FROM slots LIMIT 1')
        dest.rename(DB)
    settings=Path(str(old)+'.device.json')
    if settings.exists() and json.loads(settings.read_text('utf8')).get('gpu') is True:
        Path(str(DB)+'.device.json').write_text('{"gpu": true}','ascii')


def show(port):
    if '--no-browser' not in sys.argv:
        os.startfile('http://127.0.0.1:'+str(port)+'/')


def main():
    HOME.mkdir(parents=True,exist_ok=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.restype=ctypes.c_void_p
    mutex=kernel.CreateMutexW(None,False,'Local\\'+NAME+'Running')
    if not mutex:raise OSError('mutex')
    if ctypes.get_last_error()==183:
        for i in range(60):
            if PORT.exists():
                port=int(PORT.read_text('ascii'))
                if 0<port<65536:
                    show(port)
                    return
            time.sleep(.1)
        raise OSError('busy')
    PORT.unlink(missing_ok=True)
    if LINK.exists() and not WEIGHT.exists():
        try:
            external=Path(json.loads(LINK.read_text('utf8')))
            if (external.drive and not external.drive.startswith('\\') and external.name=='qwen3.gguf'
                    and external.stat().st_size==local_setup.ARTIFACTS['qwen3.gguf'][2]):
                local_setup.EXTERNAL_MODEL=models.MODEL_PATH=external
        except (ValueError,TypeError,OSError):pass
    import app
    with app.serve(DB,0) as server:
        try:
            tmp=PORT.with_suffix('.tmp')
            tmp.write_text(str(server.server_port),'ascii')
            tmp.replace(PORT)
            show(server.server_port)
            server.serve_forever()
        finally:
            PORT.unlink(missing_ok=True)
            server.setup.close()
            server.pairing.stop()
            models.engine.stop()


if __name__=='__main__':
    if sys.argv[1:2] in (['--model'],['--archive']):
        try:
            (import_runtime if sys.argv[1]=='--model' else import_archive)(Path(sys.argv[2]))
        except Exception:
            sys.exit(1)
    else:
        try:main()
        except Exception as exc:
            ctypes.windll.user32.MessageBoxW(None,'启动失败（'+type(exc).__name__+'）。请检查默认浏览器、安装完整性及数据目录权限。\n'+str(HOME),'记忆只有 4KB',16)
            sys.exit(1)
