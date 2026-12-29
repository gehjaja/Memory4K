import argparse
import json
import secrets
import threading
import webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

from models import Error, ROOT, engine
from store import initialize,dispatch
from lan import Pairing
from local_setup import Setup

STATIC = {'/study.js':('study.js','text/javascript'),'/study.css':('study.css','text/css'),'/desktop.js':('desktop.js','text/javascript'),'/':('index.html','text/html'),'/style.css':('style.css','text/css'),
          '/transfer.js':('transfer.js','text/javascript'),'/review.js':('review.js','text/javascript'),'/ui.js':('ui.js','text/javascript'),'/icon.svg':('icon.svg','image/svg+xml')}


class Job:
    def __init__(self):
        self.done=0
        self.stopped=threading.Event()

    def progress(self,n):
        self.done=n
        if self.stopped.is_set():
            raise Error('已停止。本组结果没有保存。')


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send(self,code,body,mime='application/json'):
        if isinstance(body,dict):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        return self.headers.get('Host')==self.server.host and self.headers.get('Sec-Fetch-Site','none') in ('none','same-origin')

    def do_GET(self):
        if not self.allowed() or self.path not in STATIC:
            return self.send(404,{})
        file,mime = STATIC[self.path]
        data = (ROOT/file).read_bytes()
        if file=='index.html':
            data = data.replace(b'__TOKEN__',self.server.token.encode()).replace(b'</head>',b'<script defer src="/desktop.js"></script></head>')
        self.send(200,data,mime)

    def do_POST(self):
        if (not self.allowed() or self.headers.get('Origin','http://'+self.server.host)!='http://'+self.server.host
            or self.headers.get('X-Session')!=self.server.token or self.headers.get_content_type()!='application/json'
            or not self.path.startswith('/api/')):
            return self.send(403,{'error':'会话已过期，请刷新'})
        try:
            n = int(self.headers.get('Content-Length',0))
            if not 0<n<=160000:
                raise Error('请求体过大或为空')
            data = json.loads(self.rfile.read(n))
            op = self.path[5:]
            if op=='quit':
                self.send(200,{'ok':True})
                threading.Thread(target=self.server.shutdown).start()
                return
            ticket=data.get('ticket')
            if op in ('studyStatus','studyStop'):
                job=self.server.jobs.get(ticket)
                if job and op=='studyStop':job.stopped.set()
                result=dict(done=job.done if job else -1)
            elif ticket and op in ('observe','groupObserve','groupChat'):
                if not isinstance(ticket,str) or not 1<=len(ticket)<=80:raise Error('无效的进度编号')
                job=Job()
                if self.server.jobs.setdefault(ticket,job) is not job:raise Error('该任务正在运行。')
                try:result=dispatch(self.server.db,op,data,job.progress)
                finally:self.server.jobs.pop(ticket,None)
            elif op.startswith('local'):result=self.server.setup.handle(op,data)
            elif op.startswith('lan'):result=self.server.pairing.handle(op,data)
            else:result=dispatch(self.server.db,op,data)
            self.send(200,result)
        except Error as e:
            self.send(400,{'error':str(e)})
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError):
            self.send(400,{'error':'请求字段格式不正确，请检查输入'})
        except (ConnectionError,BrokenPipeError):
            pass
        except Exception:
            self.send(500,{'error':'操作失败，请检查本地存储、配置或模型服务'})


def serve(db,port=0):
    server = ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.host = '127.0.0.1:'+str(server.server_port)
    server.token = secrets.token_hex(24)
    server.db = db
    server.pairing = Pairing(db)
    server.jobs = {}
    server.setup = Setup(db)
    initialize(db)
    return server


if __name__=='__main__':
    args = argparse.ArgumentParser()
    args.add_argument('--db',type=Path,default=ROOT/'data/lab.sqlite3')
    args.add_argument('--port',type=int,default=17409)
    args.add_argument('--no-browser',action='store_true')
    options = args.parse_args()
    try:
        server = serve(options.db,options.port)
    except OSError as exc:
        if exc.winerror!=10048 or options.no_browser:
            raise
        print("端口已占用，请检查已启动的窗口，或使用 --port 切换。")
        raise SystemExit(1)
    with server:
        url = 'http://'+server.host+'/'
        print('记忆只有 4KB  '+url+'   按 Ctrl+C 退出',flush=True)
        if not options.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.setup.close()
            server.pairing.stop()
            engine.stop()

