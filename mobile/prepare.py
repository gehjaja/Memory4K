from pathlib import Path
import json
import sys
import shutil
import os

here=Path(__file__).resolve().parent
os.chdir(here)
root=here.parent
sys.path.insert(0,str(root))
import experiment,models,research
assets=here/os.environ.get('MEMORY4K_ASSETS','assets')
assets.mkdir(exist_ok=True)
templates={k:{**models.preset(k),'env':''} for k in models.PRESETS}
templates['local'].update(name='离线 Qwen',timeout=240,retries=0)
templates['custom']['base']='https://api.example.com/v1'
rules={'study':research.RULES,'templates':templates,'instructions':experiment.RULES,'splitPattern':experiment.NOTE_BOUNDARY,'recallPattern':experiment.RECALL_PATTERN,'recallRule':experiment.RECALL_RULE,'recallProtocol':experiment.RECALL_PROTOCOL,'recallEmpty':experiment.RECALL_EMPTY,'probes':experiment.PROBES,'persona':experiment.PERSONA}
(assets/'rules.json').write_text(json.dumps(rules,ensure_ascii=False),'utf8')

def section(s,a,b,text):
    i=s.index(a)
    return s[:i]+text+s[s.index(b,i):]

for name in ('icon.svg','style.css','transfer.js','study.js','study.css'):
    shutil.copyfile(root/name,assets/name)
for name in ('phone.css','phone.js'):
    shutil.copyfile(name,assets/name)
s=(root/'index.html').read_text('utf8')
s=s.replace('<meta name="session" content="__TOKEN__">','''<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'">''')
s=s.replace('</head>','<link rel="stylesheet" href="/phone.css"><script defer src="/phone.js"></script></head>')
s=s.replace('>对话实验</button>','>对话</button><button id="memNav" data-i="chip">记忆</button>').replace('>记忆回放</button>','>回放</button>').replace('>人格探针</button>','>探针</button>')
s=s.replace('>遗忘实验</button>','>遗忘</button>')
s=s.replace('>创建分支</button>','>分支</button>')
s=s.replace('<div id="stream">','''<button id="mini" aria-label="查看记忆"><span id="miniText"></span><span id="miniTrack"><span id="miniBar"></span></span><span>查看 ›</span></button><div id="stream">''')
s=s.replace('<div class="suggest">','''<div id="onboarding" hidden><button id="getModel" class="primary">下载或导入模型</button><button class="outline" id="getApi">使用 API</button></div><div class="suggest">''')
s=s.replace('<aside class="card">','<aside id="memView" class="card">')
s=s.replace('<textarea id="input" rows="2"','<textarea id="input" rows="2"')
s=s.replace('仅发送人格、长期记忆和当前输入','仅当前输入、人格与记忆')
(assets/'index.html').write_text(s,'utf8')

s=(root/'ui.js').read_text('utf8')

s=section(s,'const session =','function notify',"""async function api(op,p={}){
  return phoneCall(op,{branch:B?.id||1,rev:B?.rev,...p})
}
""")
s=section(s,"$('input').onkeydown=","document.querySelectorAll('.suggest", "")
s=section(s,"function pageTab(key)", "for(const key of ['home'", """function pageTab(key){
  phonePage(key)
}
""")
s=s.replace('  refreshHistory(old?.id!==B.id)','  refreshHistory(old?.id!==B.id)\\n  phoneState()'.replace('\\n','\n'))
s=s.replace('<label>环境变量名（任选一种凭据）','<label hidden>环境变量名（任选一种凭据）')
s=s.replace("手填密钥通过 Windows 当前用户加密保护。","密钥用 Android Keystore 加密，保存前需确认地址。")
s=s.replace("内置本地","离线模型")
s=s.replace("  fill(previous||S.templates.openai)","  fill(previous||S.templates.openai)\n  phoneSettings(id)")
s=s.replace("await refresh();settings(r.slot);notify('已保存。在主界面右上角选择使用的槽位。')","await refresh();settings(r.slot);notify('已保存。可先测试，再点「使用此槽位」。')")
s=s.replace("$('input').focus()\n  },'正在对话", "$('input').blur()\n  },'正在对话")
s=s.replace("    const text=$('input').value", "    const text=$('input').value\n    $('input').blur()")
s=section(s,"  const link=document.createElement('a')","window.addEventListener('DOMContentLoaded'",r"""  exportText(B.name+'-实验报告.txt',body.join('\n\n'))
}
$('help').onclick=phoneHelp
""")
# phone.js is deferred and loads after ui.js, so look up phoneHelp at click time.
s=s.replace("$('help').onclick=phoneHelp","$('help').onclick=()=>phoneHelp()")
(assets/'ui.js').write_text(s,'utf8')
s=(root/'review.js').read_text('utf8')
s=s[:s.index("  const a=document.createElement('a')")]+r"""  exportText('探针对照-'+$('shotA').value+'-'+$('shotB').value+'.txt','记忆只有 4KB · 探针对照\n'+summary+'\n\n'+body.join('\n\n————\n\n'))
}
"""
(assets/'review.js').write_text(s,'utf8')
shutil.copyfile('NOTICE.txt',assets/'notices.txt')

