"""Explicit source and signed-APK allowlist. Excludes app databases and signing material."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import os
import sys
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parent
APK='Memory4K-2.0.0.apk'
APK_FILE=ROOT/'mobile'/'out'/APK
FILES=[
    'test_walkthrough.cjs','实验记录/操作图解.md',
    '实验记录/界面/abstraction.png','实验记录/界面/archive.png','实验记录/界面/choices.png',
    '实验记录/界面/parallel.png','实验记录/界面/reunion.png',
    '实验记录/一册版画.m4k.txt','实验记录/满载时.md','实验记录/满载原始记录.json','实验记录/生成满载记录.py','test_full_memory.py','test_parallel_live.py','实验记录/五路同行.html','实验记录/五路模板.html.in','实验记录/五路同行原始记录.json','实验记录/生成分叉记录.py','实验记录/五路同行.md',
    'test_control.py','实验记录/等字节对照原始记录.json','test_report.cjs','V2.0实验指南.md','2.0.0验收记录.md','实验记录/告别之后.html','实验记录/告别实验原始记录.json','实验记录/生成手记.py',
    'installer/build.py','installer/components.json','installer/desktop_main.py','installer/Memory4K.cs','installer/setup.iss','installer/smoke.cjs','installer/安装与升级.md',
    'research.py','study.py','study.js','study.css','test_study.py','test_study_live.py','test_farewell.py','test_study_ui.cjs',
    'mobile/src/Research.java','1.2.0验收记录.md','test_local_setup.py','README.md','手机版使用说明.md','验收记录.md','启动记忆实验室.cmd','.gitignore',
    'local_setup.py','desktop.js','app.py','lan.py','store.py','experiment.py','models.py','index.html','icon.svg',
    'style.css','ui.js','review.js','transfer.js','install-lan.ps1','install-local.ps1',
    'test_devices.cjs','test_lab.py','test_live.py','test_restart.py','test_revision.py','test_upgrade.py','test_lan.py',
    'test_ui.cjs','test_revision.cjs','test_transfer.cjs','pack_release.py',
    'mobile/.gitignore','mobile/README.md','mobile/NOTICE.txt','mobile/验收记录.md','mobile/验收输出.txt',
    'mobile/build.ps1','mobile/build-env.ps1','mobile/prepare.py','mobile/package_apk.py',
    'mobile/CMakeLists.txt','mobile/native.ps1','mobile/inference.cpp','mobile/AndroidManifest.xml',
    'mobile/phone.css','mobile/phone.js','mobile/res/values/strings.xml','mobile/res/drawable/launcher.xml',
    'mobile/lib/zxing.jar','mobile/lib/arm64-v8a/libmemory4k.so','mobile/lib/x86_64/libmemory4k.so',
    'mobile/src/ModelDownload.java','mobile/src/Main.java','mobile/src/Lab.java','mobile/src/Inference.java','mobile/src/Scanner.java',
    'mobile/src/Transfer.java','mobile/test-env.ps1','mobile/start-test.ps1',
    'mobile/tests/AndroidManifest.xml','mobile/tests/Checks.java','mobile/tests/ApiChecks.java',
    'mobile/tests/LanChecks.java','mobile/tests/build-tests.ps1','mobile/tests/lan_android.py',
    'mobile/tests/device_ui.py','mobile/tests/research_ui.py','mobile/tests/sample_ui.py','mobile/tests/DownloadSmoke.java','mobile/tests/layout.cjs','mobile/tests/api_android.py','mobile/out/'+APK,'mobile/out/'+APK+'.sha256',
    'mobile/out/2.0/model-import-ready.png','mobile/out/2.0/full-preview.png','mobile/out/2.0/full-memory.png','mobile/out/2.0/v2-group.png','mobile/out/2.0/v2-tally.png','mobile/out/2.0/v2-home.png','mobile/out/2.0/v2-sample.png','mobile/out/2.0/v2-transfer.png',
    'mobile/out/2.0/v2-archive.png','mobile/out/2.0/v2-preview.png','mobile/out/2.0/history.png',
    'mobile/out/2.0/landscape.png','mobile/out/2.0/archive.png',
    'mobile/out/手机首页.png','mobile/out/记忆导入.png','mobile/out/横屏对话.png','mobile/out/记忆回放.png',
    'mobile/out/回忆对照/旧版回答.png','mobile/out/回忆对照/旧版记忆.png',
    'mobile/out/回忆对照/修正后回答.png','mobile/out/回忆对照/修正后记忆.png'
]


def check_apk():
    expected=APK_FILE.with_suffix('.apk.sha256').read_text('ascii').strip()
    if sha256(APK_FILE.read_bytes()).hexdigest()!=expected:raise ValueError('APK hash mismatch')
    with ZipFile(APK_FILE) as package:
        for kind in ['arm64-v8a','x86_64']:
            path=f'lib/{kind}/libmemory4k.so'
            if package.read(path)!=(ROOT/'mobile'/path).read_bytes():raise ValueError('stale JNI library')
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable,'-X','utf8',ROOT/'mobile/prepare.py'],check=True,
                           env=dict(os.environ,MEMORY4K_ASSETS=temp))
            expected={'assets/'+f.name:f for f in Path(temp).iterdir()}
            if set(expected)!={n for n in package.namelist() if n.startswith('assets/')}:raise ValueError('APK asset list')
            for entry,f in expected.items():
                if package.read(entry)!=f.read_bytes():raise ValueError('stale asset: '+entry)
        if package.testzip() or any(n.endswith(('.p12','.der','.dpapi','.db','.sqlite3','.gguf','.jks')) for n in package.namelist()):
            raise ValueError('invalid package')


def pack(windows=False,out=None):
    check_apk()
    files=FILES
    if windows:
        files=[p for p in FILES if p.startswith('mobile/out/') or p in ('installer/安装与升级.md','mobile/README.md','mobile/NOTICE.txt') or
               p.startswith('实验记录/') and not p.endswith(('.py','.in')) or
               ('/' not in p and not p.startswith(('test_', 'pack_', '.', '验收记录')))]
        deps=ROOT/'lan_packages'
        if not (deps/'_cffi_backend.cp312-win_amd64.pyd').exists():raise ValueError('install-lan.ps1 required')
        for p in sorted(deps.rglob('*')):
            rel=p.relative_to(deps)
            if not p.is_file() or '__pycache__' in rel.parts or rel.parts[0]=='bin':continue
            if p.suffix not in ('','.py','.pyd','.pyi','.txt','.json','.typed','.cfg','.h','.APACHE','.BSD'):raise ValueError(p)
            files.append(p.relative_to(ROOT).as_posix())
    out=out or ROOT/('Memory4K-2.0.0-Windows.zip' if windows else 'Memory4K-2.0.0-source.zip')
    temp=out.with_suffix('.zip.partial')
    with ZipFile(temp,'w',compression=ZIP_DEFLATED,compresslevel=9) as bundle:
        for path in files:
            source=ROOT/path
            if source.resolve()!=source or not source.is_file():raise ValueError(path)
            bundle.write(source,'memory4k/'+path)
    with ZipFile(temp) as bundle:
        if bundle.testzip() or len(bundle.namelist())!=len(set(files)):raise ValueError('archive verification')
        for path in files:
            if bundle.read('memory4k/'+path)!=(ROOT/path).read_bytes():raise ValueError('source changed')
    os.replace(temp,out)
    print(out.name,len(files),'verified files',out.stat().st_size,'bytes',sha256(out.read_bytes()).hexdigest())


if __name__=='__main__':
    pack()
    if '--windows' in os.sys.argv:pack(True)
