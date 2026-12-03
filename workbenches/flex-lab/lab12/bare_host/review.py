import base64
import json
import re
import struct
from pathlib import Path
HERE=Path(__file__).resolve().parent

def metrics(path):
    raw=path.read_bytes()
    doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
    counts=[sum(doc['accessors'][p.get('indices',p['attributes']['POSITION'])]['count']//3 for p in m['primitives']) for m in doc['meshes']]
    return {'bytes':len(raw),'triangles':sum(counts[n['mesh']] for n in doc['nodes'] if 'mesh' in n),
            'uniqueTriangles':sum(counts),'primitivesInstanced':sum(len(doc['meshes'][n['mesh']]['primitives']) for n in doc['nodes'] if 'mesh' in n)}

def build(out):
    shell=(HERE.parent/'heater_shaker_master/Sources/review-shell.html.in').read_text()
    shell=shell[:shell.index('var Di=document.querySelector("main")')]+(HERE/'review.js').read_text()+'})();</script></body></html>'
    shell=shell.replace('热振荡模块 GEN1','Flex 空主机')
    nav=''.join(f'<button data-view="{key}">{v}</button>' for key,v in [('overall','整机'),('deck','固定底架'),('seat','安装孔'),('carriage','龙门挂座'),('rear','后盖与接口')])
    shell=re.sub(r'<nav .*?</nav>.*?</div>','<nav aria-label="观察部位">'+nav+'</nav></div>',shell,count=1)
    shell=re.sub(r'<div class="motion".*?</div>','<div class="motion"><button id="door" disabled>打开前门</button><label>前门开度<input id="door-position" type="range" min="0" max="100" value="0" disabled></label><span id="door-status"></span></div>',shell,count=1)
    for i in (0,1):
        path=HERE/'GLB'/f'Flex_Bare_Host_LOD{i}.glb';stats=metrics(path)
        caption=f'<strong>LOD {i}</strong><span>{stats["bytes"]/1e6:.2f} MB</span><span>{stats["triangles"]:,} 三角面</span>'
        shell=re.sub(r'<strong>LOD '+str(i)+r'</strong>.*?</span><span>.*?</span>',caption,shell,count=1)
        shell=shell.replace(f'id="asset{i}" data-bytes="0">AA==',f'id="asset{i}" data-bytes="{stats["bytes"]}">'+base64.b64encode(path.read_bytes()).decode())
    out.write_text(shell)
if __name__=='__main__':
    import sys
    build(Path(sys.argv[1]))
