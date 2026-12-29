"""Transport layer. No access to experiment storage."""
import atexit
import base64
import ctypes as ct
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "runtime"
MODEL_PATH = RUNTIME / "qwen3.gguf"
LOCAL = "Qwen3-4B-Instruct-2507-Q4_K_M"
PRESETS = {
    "local": ("本地 Qwen", "local", "local://qwen", LOCAL, ""),
    "openai": ("OpenAI", "openai", "https://api.openai.com/v1", "gpt-4o-mini", "OPENAI_API_KEY"),
    "gemini": ("Gemini", "gemini", "https://generativelanguage.googleapis.com/v1beta", "gemini-2.5-flash", "GEMINI_API_KEY"),
    "deepseek": ("DeepSeek", "openai", "https://api.deepseek.com", "deepseek-chat", "DEEPSEEK_API_KEY"),
    "custom": ("自定义兼容接口", "openai", "http://127.0.0.1:11434/v1", "qwen2.5:7b", ""),
}


class Error(ValueError):
    pass


def preset(tag):
    if tag not in PRESETS:
        raise Error("没有这个模板")
    name, provider, base, model, env = PRESETS[tag]
    return dict(name=name, provider=provider, base=base, model=model, env=env, timeout=120, retries=1)


def protect(value, decrypt=False):
    class Blob(ct.Structure):
        _fields_ = [('size', ct.c_uint32), ('data', ct.c_void_p)]
    if os.name != 'nt':
        raise Error('当前平台请使用环境变量')
    data = base64.b64decode(value) if decrypt else value.encode()
    buf = ct.create_string_buffer(data)
    src, dst = Blob(len(data), ct.addressof(buf)), Blob()
    lib = ct.windll.crypt32
    func = lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    if not func(ct.byref(src), None, None, None, None, 1, ct.byref(dst)):
        raise Error("Windows 凭据保护失败，请检查当前用户或改用环境变量")
    try:
        raw = ct.string_at(dst.data, dst.size)
        return raw.decode() if decrypt else base64.b64encode(raw).decode()
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(dst.data))


def public(slot):
    return {**{k:v for k,v in slot.items() if k != 'secret'},
            'masked': '••••••••' if slot.get('secret') else ''}


def configure(p, old):
    s = {k:str(p.get(k, '')).strip() for k in ('name','base','provider','env','model')}
    s['base'] = s['base'].rstrip('/')
    for k, low, high in [('timeout', 2, 300), ('retries', 0, 3)]:
        if type(p.get(k)) != int or not low <= p[k] <= high:
            raise Error(f"{k} 应在 {low} 到 {high} 之间")
        s[k] = p[k]
    if not 1 <= len(s['name']) <= 40 or s['provider'] not in ('openai','gemini','local'):
        raise Error('检查槽位名称和 Provider')
    if s['provider'] == 'local':
        if p.get('key') or s['env']:
            raise Error('内置模型无需密钥')
        return {**s, 'base':'local://qwen', 'model':LOCAL, 'secret':''}
    url = urllib.parse.urlsplit(s['base'])
    if (url.scheme not in ('http','https') or not url.hostname or url.username is not None
            or not re.fullmatch(r'https?://[a-zA-Z0-9.:-]+[/a-zA-Z0-9._~-]*', s['base'])
            or (url.scheme == 'http' and url.hostname not in ('127.0.0.1','localhost'))):
        raise Error('请使用 HTTPS Base URL，禁止携带凭据或查询参数。仅本机允许 HTTP')
    if not re.fullmatch(r'[\w./:@+-]{1,180}', s['model']):
        raise Error('检查 Model 名称')
    if s['env'] and not re.fullmatch(r'[A-Z][A-Z0-9_]{0,63}_API_KEY',s['env']):
        raise Error('环境变量名须为大写并以 _API_KEY 结尾')
    key = p.get('key','').strip()
    if key and (s['env'] or p.get('confirm') is not True or not re.fullmatch(r'[!-~]{1,1024}',key)):
        raise Error('只能选择一种密钥来源，手填 Key 需明确确认')
    if s['env'] and (old.get('env'),old.get('base')) != (s['env'],s['base']) and p.get('confirm') is not True:
        raise Error('请确认允许将环境变量凭据用于此地址')
    s['secret'] = ''
    if key:
        s['secret'] = protect(key)
    elif old.get('secret') and not s['env'] and not p.get('clear'):
        if old['base'] != s['base'] or old['provider'] != s['provider']:
            raise Error('切换地址或协议时，请先清除或重新填写密钥')
        s['secret'] = old['secret']
    return s


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


local_http = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
remote_http = urllib.request.build_opener(NoRedirect())


def attach_lifetime(process):
    # A job with KILL_ON_JOB_CLOSE also covers closing the console window.
    if os.name != 'nt':
        return None
    from ctypes import wintypes as w

    class Limits(ct.Structure):
        _fields_ = [('per_process',ct.c_int64),('per_job',ct.c_int64),
                    ('flags',w.DWORD),('min_ws',ct.c_size_t),('max_ws',ct.c_size_t),
                    ('active',w.DWORD),('affinity',ct.c_size_t),('priority',w.DWORD),
                    ('schedule',w.DWORD)]

    class Extended(ct.Structure):
        _fields_ = [('basic',Limits),('io',ct.c_uint64*6),('memory',ct.c_size_t*4)]

    kernel = ct.WinDLL('kernel32',use_last_error=True)
    kernel.CreateJobObjectW.restype = w.HANDLE
    handle = w.HANDLE(kernel.CreateJobObjectW(None,None))
    info = Extended()
    info.basic.flags = 0x2000
    if (handle and kernel.SetInformationJobObject(handle,9,ct.byref(info),ct.sizeof(info))
            and kernel.AssignProcessToJobObject(handle,w.HANDLE(int(process._handle)))):
        return handle
    if handle:
        kernel.CloseHandle(handle)
    return None


class Engine:
    job = None
    process = None
    lock = threading.RLock()
    gpu = False
    device = ''

    def active(self):
        return self.device if self.process and self.process.poll() is None else ''

    def watch(self,proc,proof):
        with proc.stderr as stream:
            for line in stream:
                match=re.search(rb'offloaded (\d+)/(\d+) layers to GPU',line)
                if match and int(match[1])>0:
                    proof.append(match[1].decode()+'/'+match[2].decode())

    def start(self):
        with self.lock:
            if self.process and self.process.poll() is None:
                return self.base, self.key
            self.stop()
            exe = RUNTIME/('vulkan' if self.gpu else 'llama')/'llama-server.exe'
            model = MODEL_PATH
            if not exe.exists() or not model.exists():
                raise Error('本地模型尚未准备好，请点击「本地模型」下载，或切换到 API 槽位')
            self.device=''
            proof=[]
            args=['-ngl','0','--log-disable']
            if self.gpu:
                try:
                    probe=subprocess.run([str(exe),'--list-devices'],cwd=exe.parent,capture_output=True,
                                         timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
                except (OSError,subprocess.TimeoutExpired):
                    raise Error('无法启动 Vulkan，请检查显卡驱动或切换 CPU') from None
                devices=re.findall(r'(?m)^\s*(Vulkan\d+): (.+?) \(\d+ MiB',probe.stdout.decode('utf8','replace')+'\n'+probe.stderr.decode('utf8','replace'))
                if not devices:raise Error('未发现可用 Vulkan 显卡，请更新驱动或选择 CPU。')
                ident,name=next((d for d in devices if 'NVIDIA' in d[1]),devices[0])
                args=['--device',ident,'-ngl','99']
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0))
                port = sock.getsockname()[1]
            self.key = secrets.token_hex(32)
            self.base = f'http://127.0.0.1:{port}/v1'
            self.process = subprocess.Popen(
                [str(exe),'-m',str(model),'--host','127.0.0.1','--port',str(port),
                 '-t','8','-tb','12','-c','24576','-np','1','--no-webui','--no-slots',*args,
                 '--cache-ram','0','--api-key',self.key,'-a',LOCAL],
                cwd=exe.parent, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE if self.gpu else subprocess.DEVNULL, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if self.gpu:threading.Thread(target=self.watch,args=(self.process,proof),daemon=True).start()
            self.job = attach_lifetime(self.process)
            for _ in range(200):
                if self.process.poll() is not None:
                    break
                try:
                    req = urllib.request.Request(self.base+'/models',headers={'Authorization':'Bearer '+self.key})
                    with local_http.open(req, timeout=1) as res:
                        if LOCAL in res.read().decode():
                            if self.gpu and not proof:
                                self.stop()
                                raise Error('没有检测到模型层加载到 GPU，请检查显存或切换 CPU。')
                            self.device=(name+' · '+proof[0]+' 层') if self.gpu else 'CPU' 
                            return self.base, self.key
                except OSError:
                    time.sleep(.15)
            self.stop()
            raise Error('本地模型启动失败，请检查组件、驱动、可用内存和显存')

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(8)
        if self.job:
            ct.windll.kernel32.CloseHandle(self.job)
            self.job = None


engine = Engine()
atexit.register(engine.stop)
SCHEMA = dict(type='object', properties={
    'reply':dict(type='string'),
    'action':dict(type='string', enum=['keep','add','rewrite']),
    'memory':dict(type='string'),
    'reason':dict(type='string')
}, required=['reply','action','memory','reason'], additionalProperties=False)


def request_data(slot, base, system, user, structured):
    if slot['provider']=='gemini':
        cfg = dict(temperature=0)
        if structured:
            cfg['responseMimeType'] = 'application/json'
        return base+'/models/'+urllib.parse.quote(slot['model'],safe='')+':generateContent', dict(
            systemInstruction={'parts':[{'text':system}]},
            contents=[{'role':'user','parts':[{'text':user}]}], generationConfig=cfg)
    body = dict(model=slot['model'], temperature=0, messages=[
        dict(role='system',content=system),dict(role='user',content=user)])
    if slot['provider']=='local':
        body.update(max_tokens=1024, cache_prompt=False, seed=42)
        if structured:
            schema = SCHEMA
            if structured=='compact':
                schema = dict(SCHEMA,properties=dict(SCHEMA['properties'],
                    action=dict(type='string',enum=['keep','rewrite'])))
            body['response_format']={'type':'json_object','schema':schema}
    return base+'/chat/completions', body


def call(slot, system, user, structured=False):
    if slot['provider']=='local':
        with engine.lock:
            return _call(slot,system,user,structured)
    return _call(slot,system,user,structured)


def _call(slot, system, user, structured=False):
    base, key = slot['base'], ''
    if slot['provider']=='local':
        base, key = engine.start()
    elif slot['env']:
        key = os.environ.get(slot['env'],'')
        if not key:
            raise Error('未读取到 '+slot['env']+'，请配置后重启或切换槽位')
    elif slot.get('secret'):
        key = protect(slot['secret'], True)
    url, body = request_data(slot,base,system,user,structured)
    gemini = slot['provider']=='gemini'
    headers = {'Content-Type':'application/json'}
    if key:
        if not re.fullmatch(r'[!-~]+',key):
            raise Error('Key 格式无效')
        headers.update({'x-goog-api-key':key} if gemini else {'Authorization':'Bearer '+key})
    req = urllib.request.Request(url, json.dumps(body,ensure_ascii=False).encode(), headers)
    http = local_http if urllib.parse.urlsplit(url).hostname in ('localhost','127.0.0.1') else remote_http
    for attempt in range(slot['retries']+1):
        try:
            with http.open(req,timeout=slot['timeout']) as res:
                data = json.loads(res.read(2000000))
            if gemini:
                out = ''.join(p.get('text','') for p in data['candidates'][0]['content']['parts'] if not p.get('thought'))
            else:
                out = data['choices'][0]['message']['content']
            if not isinstance(out,str) or not out.strip() or (key and key in out):
                raise Error('模型返回为空或含凭据，已阻止保存')
            return out.strip()
        except urllib.error.HTTPError as exc:
            exc.close()
            msg = f'模型接口 HTTP {exc.code}，请检查地址、模型、额度及凭据，或切换槽位'
            if exc.code not in (408,429,500,502,503,504):
                raise Error(msg) from None
        except OSError:
            msg = '连接失败或超时，检查服务与网络，或切换槽位'
        except (KeyError,IndexError,TypeError,json.JSONDecodeError,AttributeError):
            raise Error('模型响应格式不兼容，请检查 Provider 和模型') from None
        if attempt < slot['retries']:
            time.sleep(0.6 * (attempt+1))
    raise Error(msg)


