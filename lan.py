"""One-time transfers. The desktop HTTP API always remains loopback-only."""
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from datetime import datetime,timezone,timedelta

from models import Error,ROOT,MODEL_PATH
import store

PRIVATE=tuple(map(ipaddress.ip_network,['10.0.0.0/8','172.16.0.0/12','192.168.0.0/16']))
MODEL=MODEL_PATH
EXPECTED=2497281120
LINK_SECONDS=180
LIMIT=128000
APK=ROOT/'mobile/out/Memory4K-2.0.0.apk'


def verified_apk():
    # Only the signed output whose digest was recorded by the build can be offered.
    try:
        if not 0<APK.stat().st_size<32*1024*1024:return None
        expected=APK.with_suffix('.apk.sha256').read_text('ascii').strip().lower()
        contents=APK.read_bytes()
        digest=hashlib.sha256(contents).hexdigest()
        if hmac.compare_digest(digest,expected):return contents,digest
    except (OSError,ValueError,TypeError):
        pass
    return None


def addresses():
    if os.name=='nt':
        # Kept independent of the DNS resolver, which may point to a TUN adapter.
        info=subprocess.check_output([os.path.join(os.environ['SystemRoot'],'System32','ipconfig.exe')],
                                     timeout=5,creationflags=subprocess.CREATE_NO_WINDOW).decode('ascii','ignore')
        candidates=re.findall(r'IPv4[^\n:]*:\s*(\d+(?:\.\d+){3})',info)
    else:
        candidates=[s[4][0] for s in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET,socket.SOCK_STREAM)]
    return list(dict.fromkeys(x for x in candidates if any(ipaddress.ip_address(x) in n for n in PRIVATE)))


def validate(payload):
    if (not isinstance(payload,dict) or set(payload)!={'format','persona','cap','memory'}
       or payload['format']!='memory4k-1' or type(payload['cap'])!=int
       or payload['cap'] not in (1024,4096,16384) or not isinstance(payload['memory'],str)
       or not isinstance(payload['persona'],str) or not payload['persona'].strip()
       or len(payload['persona'].encode())>2048 or len(payload['memory'].encode())>payload['cap']):
        raise Error('收到的记忆格式或容量不符合要求')
    return payload


def certificate(host):
    if str(ROOT/'lan_packages') not in sys.path:
        sys.path.insert(0,str(ROOT/'lan_packages'))
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key=ec.generate_private_key(ec.SECP256R1())
    name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'Memory4K temporary transfer')])
    now=datetime.now(timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=10))
          .not_valid_after(now+timedelta(hours=2))
          .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host))]),critical=False)
          .sign(key,hashes.SHA256()))
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    with tempfile.TemporaryDirectory() as tmp:
        pem=Path(tmp)/'session.pem'
        pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM)+key.private_bytes(
            serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        ctx.load_cert_chain(pem)
    return ctx,cert.fingerprint(hashes.SHA256()).hex()


class TransferServer(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False
    def __init__(self,*args):
        self.clients=threading.BoundedSemaphore(6)
        super().__init__(*args)
        if os.name=='nt':
            self.socket.set_inheritable(False)

    def verify_request(self,request,peer):
        ip=ipaddress.ip_address(peer[0])
        return any(ip in net for net in PRIVATE) or ip.is_loopback

    def process_request(self,request,peer):
        if not self.clients.acquire(False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,peer)
        except Exception:
            self.clients.release()
            raise

    def process_request_thread(self,request,peer):
        try:
            request.settimeout(8)
            if self.link.context is None:
                self.finish_request(request,peer)
            else:
                with self.link.context.wrap_socket(request,server_side=True) as transport:
                    self.finish_request(transport,peer)
        except (OSError,ValueError):
            pass
        finally:
            self.shutdown_request(request)
            self.clients.release()

    def handle_error(self,*args):
        pass


class TransferHandler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send_body(self,n):
        self.send_response(200)
        self.send_header('Content-Length',str(n))
        self.send_header('Content-Type','application/octet-stream')
        self.send_header('Cache-Control','no-store')
        self.end_headers()

    def transfer(self):
        x=self.server.link
        upload=x.mode=='receive'
        if (self.path!='/v1' or self.command!=('POST' if upload else 'GET')
            or not hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+x.token).encode())
            or self.headers.get('Origin') or self.headers.get('Transfer-Encoding')):
            self.send_error(403)
            return
        with x.guard:
            if x.status!='waiting' or time.monotonic()>=x.expires:
                self.send_error(410)
                return
            x.status='working'
            x.client=self.connection
        try:
            self.connection.settimeout(25)
            if upload:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=LIMIT:raise Error('文件过大')
                body=self.rfile.read(n)
                if len(body)!=n:raise Error('传输中断')
                incoming=validate(json.loads(body.decode()))
                self.send_body(2)
                self.wfile.write(b'OK')
                x.received=incoming
            elif x.mode=='send':
                self.send_body(len(x.data))
                self.wfile.write(x.data)
            else:
                with MODEL.open('rb') as stream:
                    if os.fstat(stream.fileno()).st_size!=EXPECTED:raise Error('模型无效')
                    self.send_body(EXPECTED)
                    sent=0
                    while sent<EXPECTED:
                        chunk=stream.read(262144)
                        if not chunk or x.cancel.is_set():raise Error('中断')
                        self.wfile.write(chunk)
                        sent+=len(chunk)
                        x.progress=int(sent*100/EXPECTED)
            self.wfile.flush()
            x.status='done'
        except (OSError,ValueError,TypeError,RecursionError):
            x.status='failed'
        finally:
            x.client=None
            x.finished.set()

    do_POST=do_GET=transfer


class InstallerHandler(BaseHTTPRequestHandler):
    """Browser bootstrap before the phone has a certificate-pinning client.

    This separate HTTP server has exactly two read-only resources. No memory,
    model, desktop API or filesystem mapping is available from this handler.
    """
    def log_message(self,*args):pass

    def send_content(self,size,mime):
        self.send_response(200)
        self.send_header('Content-Length',str(size))
        self.send_header('Content-Type',mime)
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        if mime.startswith('application/'):
            self.send_header('Content-Disposition','attachment; filename="'+APK.name+'"')
        self.end_headers()

    def do_GET(self):
        x=self.server.link
        base='/'+x.token+'/'
        if self.headers.get('Host')!=x.host or self.path not in (base,base+APK.name):
            self.send_error(404)
            return
        with x.guard:
            if x.status!='waiting' or time.monotonic()>=x.expires:
                self.send_error(410)
                return
            if self.path!=base and self.command=='GET':
                x.status='working'
                x.client=self.connection
        if self.path==base:
            html=('''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>安装记忆只有 4KB</title>
<style>body{margin:12vh auto;max-width:27em;padding:0 24px;font:16px/1.7 sans-serif;color:#174738;background:#f4f7ef}
h1{margin-bottom:8px}a{display:block;text-align:center;border-radius:14px;padding:14px;color:white;text-decoration:none;background:#1d634e}
small{color:#42634f;display:block;margin-top:24px;overflow-wrap:anywhere}</style>
<h1>记忆只有 4KB</h1><p>Android 9 及以上 · 64 位<br>安装包不含模型和个人档案。</p>
<a href="'''+APK.name+'''">下载安装包</a>
<p>在可信的家庭网络中使用。请对照电脑端显示的 SHA-256 核验下载的文件。若无法核验，建议从电脑用数据线复制。</p>
<small>下载成功后，此链接将失效。随后在应用首页选择「局域网」，可接收离线模型和记忆。</small></html>''').encode()
            self.send_content(len(html),'text/html; charset=utf-8')
            if self.command=='GET':self.wfile.write(html)
            return
        try:
            self.send_content(len(x.data),'application/vnd.android.package-archive')
            if self.command=='HEAD':return
            self.wfile.write(x.data)
            self.wfile.flush()
            x.status='done'
        except OSError:
            if self.command=='GET':x.status='failed'
        finally:
            if self.command=='GET':
                x.client=None
                x.finished.set()

    do_HEAD=do_GET


class Link:
    def __init__(self,host,mode,payload=None):
        self.mode=mode
        if mode not in ('send','receive','model','apk'):raise Error('不支持的传输类型')
        if mode=='model' and (not MODEL.is_file() or MODEL.stat().st_size!=EXPECTED):
            raise Error('找不到本机 Qwen 模型')
        self.data=json.dumps(validate(payload),ensure_ascii=False).encode() if mode=='send' else None
        self.token=secrets.token_urlsafe(32)
        self.ident=secrets.token_hex(16)
        self.received=self.client=None
        self.progress=0
        self.guard=threading.Lock()
        self.cancel=threading.Event()
        self.finished=threading.Event()
        self.status='waiting'
        if str(ROOT/'lan_packages') not in sys.path:
            sys.path.insert(0,str(ROOT/'lan_packages'))
        import qrcode
        if mode=='apk':
            verified=verified_apk()
            if not verified:raise Error('尚未构建安装包或文件校验失败。')
            self.data,self.digest=verified
            self.context=None
            self.server=TransferServer((host,0),InstallerHandler)
            self.host=host+':'+str(self.server.server_port)
            self.code='http://'+self.host+'/'+self.token+'/'
        else:
            self.context,pin=certificate(host)
            self.server=TransferServer((host,0),TransferHandler)
            self.code='|'.join(('M4K1',mode,host,str(self.server.server_port),pin,self.token))
        self.server.link=self
        qr=qrcode.QRCode(border=4)
        qr.add_data(self.code)
        qr.make(fit=True)
        self.matrix=qr.get_matrix()
        self.expires=time.monotonic()+LINK_SECONDS
        self.thread=threading.Thread(target=self.serve,daemon=True)
        self.thread.start()

    def serve(self):
        self.server.timeout=.25
        try:
            while not self.finished.is_set() and time.monotonic()<self.expires and self.status=='waiting':
                self.server.handle_request()
        finally:
            self.server.server_close()
        with self.guard:
            if self.status=='waiting':self.status='expired'
        if self.status=='working' and not self.finished.wait(3600):
            self.close()

    def close(self):
        self.cancel.set()
        self.finished.set()
        conn=self.client
        if conn:
            try:conn.shutdown(socket.SHUT_RDWR)
            except OSError:pass
        self.status='closed'


class Pairing:
    def __init__(self,db):
        self.db=db
        self.lock=threading.Lock()
        self.link=None

    def stop(self):
        if self.link:
            self.link.close()
            self.link=None

    def handle(self,op,p):
        try:
            with self.lock:
                if op=='lanOptions':
                    return dict(ips=addresses(),apk=bool(verified_apk()),model=MODEL.is_file() and MODEL.stat().st_size==EXPECTED)
                if op=='lanStart':
                    if p.get('ip') not in addresses():raise Error('请选择本机的私有局域网地址')
                    data=None
                    if p['mode']=='send':
                        with store.closing(store.connect(self.db)) as db:
                            b=store.one(db,'SELECT persona,cap,memory,rev FROM branches WHERE id=?',int(p['branch']))
                        if b.pop('rev')!=p.get('rev'):raise Error('分支已变化，请刷新后重试')
                        data=dict(format='memory4k-1',**b)
                    if self.link and self.link.status=='working':raise Error('请等待当前传输完成')
                    self.stop()
                    x=self.link=Link(p['ip'],p['mode'],data)
                    return dict(id=x.ident,qr=x.matrix,code=x.code,seconds=LINK_SECONDS,port=x.server.server_port,digest=getattr(x,'digest',None))
                x=self.link
                if not x or x.ident!=p.get('id'):raise Error('配对已失效')
                if op=='lanClose':
                    self.stop()
                    return dict(ok=True)
                if op=='lanStatus':
                    result=dict(status=x.status,progress=x.progress,seconds=max(0,int(x.expires-time.monotonic())))
                    if x.status=='done' and x.mode=='receive':
                        result['payload']=x.received
                    return result
                raise Error('请求无效')
        except ImportError:
            raise Error('缺少局域网依赖，请在项目目录运行安装局域网组件脚本') from None
        except (OSError,subprocess.SubprocessError):
            raise Error('无法启动传输，请检查网卡、端口与本机权限。') from None

