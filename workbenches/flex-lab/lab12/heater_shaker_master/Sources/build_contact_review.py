"""Build the R5 geometry comparison using the verified, self-contained R4 review shell."""
from pathlib import Path
import argparse
import base64
import gzip
import hashlib
import json
import re
import struct

def encoded(path):
    return base64.b64encode(path.read_bytes()).decode('ascii')

def metrics(path):
    raw=path.read_bytes()
    n=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+n])
    queue=doc['scenes'][doc.get('scene',0)]['nodes'].copy()
    tris=0
    while queue:
        node=doc['nodes'][queue.pop()]
        queue.extend(node.get('children',[]))
        if 'mesh' in node:
            for p in doc['meshes'][node['mesh']]['primitives']:
                tris+=doc['accessors'][p.get('indices',p['attributes']['POSITION'])]['count']//3
    return len(raw),tris

def replace_once(text,old,new):
    if text.count(old)!=1:
        raise ValueError('Unexpected review shell: '+old[:75])
    return text.replace(old,new,1)

def build(args):
    raw=Path(__file__).with_name('review-shell.html.in').read_bytes()
    if hashlib.sha256(raw).hexdigest()!='41fcc0c9f716648da24c3f28a8950fd4dafdfc1bbb9a3106ed2caacce682e204':
        raise ValueError('Unexpected review template revision')
    html=raw.decode()
    for level, path in enumerate([args.lod0,args.lod1]):
        size,triangles=metrics(path)
        pat=r'(<script type="application/octet-stream" id="asset'+str(level)+r'" data-bytes=")\d+(">)[A-Za-z0-9+/=]+(</script>)'
        html,count=re.subn(pat,lambda m:m[1]+str(size)+m[2]+encoded(path)+m[3],html)
        if count!=1:raise ValueError('Missing model payload')
        pat=rf'(<strong>LOD {level}</strong>)<span title="[^"]+">[^<]+</span><span>[^<]+</span>'
        html,count=re.subn(pat,lambda m:m[1]+f'<span title="{size:,} 字节">{size/1e6:.2f} MB</span><span>{triangles:,} 三角面</span>',html)
        if count!=1:raise ValueError('Missing model metrics')
    html=html.replace('热振荡模块 GEN1 · 双档对照','热振荡模块 GEN1 R5 · 双档对照')
    html=replace_once(html,'<button data-view="overall">','<button data-view="slotTop">双侧槽缝</button><button data-view="slotEnd">铭牌侧槽口</button><button data-view="loadedContact">装板夹持</button><button data-view="wingContact">夹爪俯视</button><button data-view="overall">')
    refs=[{'offset':off,'data':base64.b64encode(gzip.compress(path.read_bytes(), compresslevel=6, mtime=0)).decode('ascii')} for path,off in [(args.adapter,args.adapter_offset),(args.plate,args.plate_offset)]]
    html=replace_once(html,'<script type="application/octet-stream" id="asset0"', '<script type="application/json" id="plate-refs">'+json.dumps(refs,separators=(',',':'))+'</script>\n<script type="application/octet-stream" id="asset0"')
    hook='e3({presets:x8,bodyName:"MODULE_BODY",caddyName:"CADDY",attachMotion:_8})'
    script=Path(__file__).with_name('contact_review.js').read_text()
    html=replace_once(html,hook,script+'\nstartContactReview(e3,x8,_8,Sa)')
    html=replace_once(html, 'observe(Di),C("overall"),Ia.hidden=!0', 'observe(Di),C("slotTop"),Ia.hidden=!0')
    args.output.write_text(html)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('lod0','lod1','plate','adapter','output'):p.add_argument('--'+n,type=Path,required=True)
    for n in ('plate','adapter'):p.add_argument('--'+n+'-offset',type=float,nargs=3,required=True)
    build(p.parse_args())
