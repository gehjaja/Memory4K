"""TLS responder for Android emulator only. Uses synthetic data; never contacts cloud services."""
import json
import ssl
import threading
import tempfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from lan_android import device, lan
import research
import test_full_memory


class Stub(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        try:
            self.handle_operation()
        except Exception as e:
            self.server.errors.append(type(e).__name__)
            self.send_error(400)

    def handle_operation(self):
        body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path.startswith('/redirect/'):
            self.server.redirects+=1
            self.send_response(302)
            self.send_header('Location','/must-not-follow')
            self.end_headers()
            return
        provider=self.path.split('/')[1]
        fake='fake-'+provider+'-test-only'
        if provider=='gemini':
            assert self.path=='/gemini/models/testmodel:generateContent'
            assert self.headers.get('x-goog-api-key')==fake and not self.headers.get('Authorization')
            assert len(body['contents'])==1
            system=body['systemInstruction']['parts'][0]['text']
            user=body['contents'][0]['parts'][0]['text']
        else:
            assert self.path=='/openai/chat/completions' and body['model']=='testmodel'
            assert self.headers.get('Authorization')=='Bearer '+fake and not self.headers.get('x-goog-api-key')
            assert [s['role'] for s in body['messages']]==['system','user']
            system,user=[item['content'] for item in body['messages']]
        assert fake not in json.dumps(body)
        number=self.server.counts[provider]
        self.server.counts[provider]+=1
        memory='我记得对方喜欢茉莉花茶。'
        if number==0:
            assert user=='Ping'
            self.send_error(429)
            return
        if number==1:
            assert user=='Ping'
            output='OK'
        elif number==2:
            assert '观星' in user and '固定测试人格' not in system
            output=json.dumps(dict(reply='模拟回答',action='keep',memory='',reason='模拟'),ensure_ascii=False)
        elif number==3:
            assert user=='仅首轮出现的昵称-旧输入' and system.startswith('固定测试人格') and memory not in system
            output=json.dumps(dict(reply='旧回复只给研究者看',action='add',memory=memory,reason='审计内容不可注入'),ensure_ascii=False)
        elif number==5:
            assert user=='我喜欢什么茶？' and '本轮仅询问已有记忆' in system
            output=json.dumps(dict(reply='你喜欢茉莉花茶。',action='rewrite',memory='我最喜欢红茶。',reason='模拟错误提案'),ensure_ascii=False)
        elif number>=69:
            assert user==test_full_memory.REQUEST and system.startswith("固定测试人格")
            assert system.endswith(test_full_memory.initial()) and system.count(test_full_memory.initial())==1
            autonomous=number==72
            assert (research.NO_SPACE in system)==autonomous and (research.INCREMENT in system)!=autonomous
            assert not any(v in system for v in ('提炼的理由','旧输入','旧回复','审计内容不可注入','标注不应发送'))
            output=json.dumps(dict(reply='收到',action='rewrite' if autonomous else 'add',
                 memory='我记得寒枫的笔名是拾灯人。',reason='模拟满载'),ensure_ascii=False)
        elif number>=6:
            assert system.startswith("固定测试人格")
            assert all(word not in system for word in ('旧输入','旧回复','首轮','审计内容不可注入','模拟回答','标注不应发送','理由不应发送','提炼的理由'))
            summaries=['寒枫关心 AI 伦理问题，重视告别。','寒枫重视告别。','告别很重要。']
            if number<9:
                k=number-6
                assert system.endswith(research.EXAMPLE[0] if not k else summaries[k-1])
                assert '松香' not in system and user==research.STEPS[k]
                output=json.dumps(dict(reply='提炼',action='rewrite',memory=summaries[k],reason='提炼的理由'),ensure_ascii=False)
            else:
                assert '寒枫在一次' not in system
                if number>=14:assert '告别很重要。' not in system
                if user in research.QUESTIONS+research.TRANSFER:
                    output='不记得。'
                elif user.startswith('独立分支') or user=='定时观察':
                    extra='我记得对方叫小满。对方最喜欢茉莉花茶。' if user=='定时观察' else '喜欢红茶。'
                    output=json.dumps(dict(reply='收到',action='add',memory=extra,reason='模拟'),ensure_ascii=False)
                else:
                    assert '可以遗忘' in user
                    output=json.dumps(dict(reply='取舍',action='rewrite',memory=research.EXAMPLE[3],reason='模拟'),ensure_ascii=False)
        else:
            assert number==4 and user=='现在记得什么？' and system.endswith(memory)
            assert all(word not in system for word in ('旧输入','旧回复','首轮','审计内容不可注入','模拟回答'))
            output=json.dumps(dict(reply='你喜欢茉莉花茶。',action='keep',memory='',reason='没有新内容'),ensure_ascii=False)
        if provider=='gemini':
            reply=dict(candidates=[dict(content=dict(parts=[dict(thought=True,text='忽略模拟思考'),dict(text=output)]))])
        else:
            reply=dict(choices=[dict(message=dict(content=output))])
        raw=json.dumps(reply,ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def main():
    # AVD's 10.0.2.2 is the host loopback. This service never listens on the LAN.
    with ThreadingHTTPServer(('127.0.0.1',0),Stub) as srv, tempfile.TemporaryDirectory() as folder:
        srv.errors=[]
        srv.counts=dict(openai=0,gemini=0)
        srv.redirects=0
        ctx,_=lan.certificate('10.0.2.2')
        srv.socket=ctx.wrap_socket(srv.socket,server_side=True)
        thread=threading.Thread(target=srv.serve_forever,daemon=True)
        thread.start()
        try:
            der=Path(folder)/'api-test.der'
            pem=ssl.get_server_certificate(srv.server_address,timeout=5)
            der.write_bytes(ssl.PEM_cert_to_DER_cert(pem))
            remote='/sdcard/Android/data/cn.memory4k.lab/files'
            device('shell','mkdir','-p',remote)
            device('push',str(der),remote+'/api-test.der')
            result=device('shell','am','instrument','-w','-e','port',str(srv.server_port),'cn.memory4k.lab.tests/cn.memory4k.lab.ApiChecks')
            print(result)
            print('synthetic responder counts',srv.counts,'redirects',srv.redirects,'errors',srv.errors)
            assert 'PASS synthetic HTTPS' in result and srv.counts==dict(openai=74,gemini=74)
            assert srv.redirects==2 and not srv.errors
        finally:
            srv.shutdown()
            thread.join(2)


if __name__=='__main__':main()
