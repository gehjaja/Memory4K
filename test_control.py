"""Counterfactual control. Handwritten stimuli only. No chat log, no external API."""
import json
import sys
import tempfile
from pathlib import Path

import experiment
import research
import models
import store

# The first four strings are the user's example. The rest are explicit interventions.
INPUTS=[
    research.EXAMPLE[0],
    '寒枫关心 AI 消失时的伦理问题，重视告别。',
    '寒枫重视告别。',
    '告别很重要。',
    '告别不重要。',
    '道别很重要。',
    '隐私很重要。',
    '效率很重要。',
    '重视告别伦理',
    ''
]


def run(db):
    assert all(experiment.size(x)==18 for x in INPUTS[3:-1])
    store.initialize(db)
    outputs=[]
    for i,memory in enumerate(INPUTS):
        branch=store.dispatch(db,'portable',dict(branch=1,rev=0,format='memory4k-1',
                            name=f'对照 {i+1}',memory=memory,cap=4096,persona=experiment.PERSONA))['branch']
        args=dict(branch=branch,rev=0)
        original=store.dispatch(db,'state',args)
        assert original['branch']['memory']==memory
        assert original['branch']['slot']==1 and original['slots'][0]['provider']=='local'
        store.dispatch(db,'observe',dict(args,suite='transfer'))
        after=store.dispatch(db,'state',args)
        answer=after['observations'].pop(0)
        assert original==after
        assert answer['questions']==research.TRANSFER and answer['memory']==memory
        assert answer['turns']==0 and answer['cap']==4096 and answer['persona']==experiment.PERSONA
        outputs.append(answer)
        print(i+1,original['used'],memory,answer['answers'][1],flush=True)
    assert len(outputs)==len(INPUTS)
    if '--record' in sys.argv:
        output=Path('installer/build/control.json')
        output.parent.mkdir(parents=True,exist_ok=True)
        output.write_text(json.dumps(dict(device=models.engine.active(),snapshots=outputs),ensure_ascii=False,indent=2),'utf8')
    print('PASS independent counterfactuals',len(outputs)*3,models.engine.active())


if __name__=='__main__':
    models.engine.gpu=True
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp)/'controls.sqlite3')
