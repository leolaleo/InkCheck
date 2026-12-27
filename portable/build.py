"""Export a self-contained browser reader from the CPU app and its verified weights."""
from base64 import b64encode
import json
from pathlib import Path
import sys

import numpy as np
from torch.nn import Conv2d, Sequential
from torch.nn.utils import fuse_conv_bn_eval

here = Path(__file__).resolve().parent
root = here.parent
sys.path.insert(0, str(root))
from inkcheck.app import demo, READERS, VERSION
from inkcheck.ocr import load

def encode(data):
    return b64encode(data).decode("ascii")

def export():
    # Store each frozen encoder once. The mixed and numeric layers use Noise.
    data = bytearray()
    encoders, heads = {}, {}
    def put(t):
        data.extend(t.detach().cpu().numpy().astype('<f4').tobytes(order='C'))
    for i, name in enumerate(['scan','noise','print']):
        model, _ = load(name)
        encoders[name] = [i, len(data)//4]
        for block in model.cnn:
            if isinstance(block, Sequential):
                layer = fuse_conv_bn_eval(block[0],block[1])
            elif isinstance(block, Conv2d):
                layer = block
            else:
                continue
            put(layer.weight.permute(2,3,1,0))
            put(layer.bias)
        for level in range(2):
            for side in ('', '_reverse'):
                suffix = '_l'+str(level)+side
                get = lambda k: getattr(model.rnn,k+suffix)
                put(get('weight_ih').T)
                put(get('weight_hh').T)
                put(get('bias_ih')+get('bias_hh'))
    for name in ['scan','noise','print','mixed','digits']:
        model, chars = load(name)
        heads[name] = [len(data)//4, chars]
        put(model.head.weight.T)
        put(model.head.bias)
    assert len(data) <= 4*3400000 and max(v[1] for v in encoders.values()) < 2400000
    return dict(enc=encoders,head=heads,weights=encode(data),wasm=encode((here/'reader.wasm').read_bytes()))

def js(d):
    return json.dumps(d, ensure_ascii=True, separators=(',',':')).replace('<','\\u003c')

def build():
    site=root/'web'
    html=(site/'index.html').read_text(encoding='utf8')
    css=(site/'style.css').read_text(encoding='utf8')
    mark="data:image/svg+xml;base64,"+encode((site/'mark.svg').read_bytes())
    html=html.replace('<link rel="stylesheet" href="/assets/style.css">','<style>'+css+'</style>').replace('/assets/mark.svg',mark)
    html=html.replace('<script defer src="/assets/app.js"></script>', '').replace(',application/pdf','').replace('PNG, JPEG, WebP or PDF','PNG, JPEG or WebP').replace('Choose one page.', 'Choose an image. For a PDF, use the Python app.').replace('Loading the trained readers...', 'Opening the local reader. If this message stays, open the downloaded HTML in Chrome or Edge.').replace('Selected entries from', 'Sample predictions were computed with the packaged models. Your uploads run in this browser using WebAssembly. Selected entries from')
    boot=dict(demos={k:demo(k) for k in ['number','line','field']},modes=READERS,version=VERSION)
    ui=(site/'app.js').read_text(encoding='utf8')
    ui=ui[:ui.index('async function api(')]+ui[ui.index('function openSet('):]
    ui=ui.replace(' Local session',' Offline reader')
    worker=(here/'worker.js').read_text(encoding='utf8')
    bridge=(here/'local.js').read_text(encoding='utf8')
    payload='const bundle='+js(boot)+';\nconst workerSource='+js(worker)+';\nconst packed='+js(export())+';\n'
    scripts='\n<script>\n"use strict";\n'+payload+bridge+'\n'+ui+'\n</script>\n'
    out=root/'InkCheck.html'
    out.write_text(html.replace('</body>',scripts+'</body>'),encoding='utf8')
    print('Created', out.name, out.stat().st_size, VERSION)

if __name__=='__main__':
    build()
