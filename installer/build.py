"""Build with x64 CPython 3.12, Pillow, .NET Framework csc and Inno Setup 7."""
from pathlib import Path
import hashlib, json, os, shutil, subprocess, sys, tempfile, zipfile
from PIL import Image,ImageDraw

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
import pack_release
BUILD=HERE/'build'
BUILD.mkdir(exist_ok=True)
VERIFY='--verify' in sys.argv
SUFFIX='-Test' if VERIFY else ''
ISCC=os.environ.get('ISCC','ISCC.exe')
PY=Path(sys.base_prefix)
ICO=BUILD/'memory.ico'


def make_icon():
    img=Image.new('RGBA',(32,32))
    draw=ImageDraw.Draw(img)
    dark='#184b40'
    mint='#c5fa94'
    for color,rects in [(dark,[(4,0,27,31),(0,4,31,27)]),
                        (mint,[(8,9,23,14),(5,12,26,21),(14,5,17,9),(9,24,13,26),(18,24,22,26)]),
                        (dark,[(10,14,12,18),(19,14,21,18)])]:
        for rect in rects:draw.rectangle(rect,fill=color)
    img.resize((256,256),Image.Resampling.NEAREST).save(ICO,sizes=[(n,n) for n in (16,24,32,48,64,128,256)])


def runtime(app):
    if sys.version_info[:2]!=(3,12) or sys.maxsize<=2**32:raise RuntimeError('requires CPython 3.12 x64')
    for name in ['pythonw.exe','python3.dll','python312.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt']:
        shutil.copyfile(PY/name,app/name)
    for f in (PY/'DLLs').iterdir():
        if f.suffix in ('.pyd','.dll') and not f.name.startswith(('_test','_ctypes_test','_tkinter','tk86','tcl86')):
            shutil.copyfile(f,app/f.name)
    (app/'python312._pth').write_text('python312.zip\n.\n','ascii')
    with zipfile.ZipFile(app/'python312.zip','w') as bundle:
        for f in sorted((PY/'Lib').rglob('*.py')):
            rel=f.relative_to(PY/'Lib')
            if rel.parts[0] in ('site-packages','idlelib','turtledemo','test','tkinter','venv','ensurepip','lib2to3'):continue
            if 'test' in rel.parts or f.name in ('sitecustomize.py','usercustomize.py'):continue
            bundle.write(f,rel.as_posix())


def build(stage):
    app=stage/'app'
    app.mkdir()
    make_icon()
    runtime(app)
    pack_release.check_apk()
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        archive=Path(tmp)/'payload.zip'
        pack_release.pack(True,archive)
        extract_payload(archive,app)
    shutil.copyfile(HERE/'安装与升级.md',stage/'安装与升级.txt')
    shutil.copyfile(ROOT/'实验记录/告别之后.html',stage/'告别之后.html')
    shutil.copyfile(ROOT/'实验记录/五路同行.html',stage/'五路同行.html')
    shutil.copyfile(ROOT/'V2.0实验指南.md',stage/'遗忘实验指南.txt')
    finish(stage,app)


def extract_payload(archive,app):
    with zipfile.ZipFile(archive) as z:
        for path in z.namelist():
            name=path.removeprefix('memory4k/')
            if name.startswith(('lan_packages/', 'mobile/out/'+pack_release.APK)) or (
                    '/' not in name and Path(name).suffix in ('.py','.js','.html','.css','.svg')):
                f=app/name
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_bytes(z.read(path))


def finish(stage,app):
    shutil.copyfile(HERE/'desktop_main.py',app/'desktop_main.py')
    shutil.copyfile(HERE/'components.json',app/'components.json')
    (app/'profile.txt').write_text('Memory4KInstallerTest' if VERIFY else 'Memory4K','ascii')
    csc=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([csc,'/nologo','/target:winexe','/platform:x64','/win32icon:'+str(ICO),
                    '/out:'+str(stage/'Memory4K.exe'),HERE/'Memory4K.cs'],check=True)
    assert not any(f.suffix in ('.db','.sqlite3','.gguf','.key') for f in stage.rglob('*'))
    subprocess.run([ISCC,'/Q','/DStage='+str(stage),'/DSuffix='+SUFFIX,
                    *(['/DVerify'] if VERIFY else []),HERE/'setup.iss'],check=True)
    package=ROOT/('Memory4K-2.0.0-Setup'+SUFFIX+'.exe')
    digest=hashlib.sha256(package.read_bytes()).hexdigest()
    package.with_suffix('.exe.sha256').write_text(digest+'\n','ascii')
    print(package,package.stat().st_size,digest)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=BUILD) as stage:build(Path(stage))
