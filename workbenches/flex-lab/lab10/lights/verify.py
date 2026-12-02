"""Render reusable GLBs and exercise the visual-state adapter on real Three.js objects."""
import argparse
import base64
import json
import os
import struct
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from surface import apply, HOSTS, TARGETS

HERE = Path(__file__).resolve().parent
IDS = {
    "robot":"R03/robot/flex_robot_base_deck_rim_r02",
    "heater1":"R03/modules/flex_heater_shaker_module_v1_left",
    "heater2":"R03/modules/flex_heater_shaker_module_v1_right",
    "temperature":"R03/modules/temperature_module_v2_left",
    "hepa":"R03/hepa/flex_hepa_uv_module",
}


def blob(doc, binary):
    j = json.dumps(doc,separators=(",",":")).encode()
    j += b" " * (-len(j)%4)
    binary += b"\x00" * (-len(binary)%4)
    return struct.pack("<4sIIII",b"glTF",2,28+len(j)+len(binary),len(j),0x4e4f534a)+j+struct.pack("<II",len(binary),0x004e4942)+binary


def check(args):
    args.output.mkdir(parents=True,exist_ok=True)
    inputs, counts = {}, {}
    for asset in sorted(set(TARGETS)|HOSTS):
        raw=(args.models/(asset+'.glb')).read_bytes()
        jlen=struct.unpack_from("<I",raw,12)[0]
        doc=json.loads(raw[20:20+jlen]); binary=raw[28+jlen:]
        if args.overlay: doc,binary=apply(doc,binary,asset)
        items=[m for m in doc["materials"] if "flexVisualLamp" in m.get("extras",{})]
        assert items, asset
        for m in items:
            lamp=m["extras"]["flexVisualLamp"]
            assert lamp["default"] in lamp["states"] and lamp["schemaVersion"]==1,asset
        counts[asset]={m["extras"]["flexVisualLamp"]["channel"]:sum(p.get("material")==doc["materials"].index(m) for me in doc["meshes"] for p in me["primitives"]) for m in items}
        assert all(counts[asset].values()),asset
        if asset in IDS.values(): inputs[asset]=base64.b64encode(blob(doc,binary)).decode()
    deps=args.dependencies.resolve()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        temp=Path(tmp)
        subprocess.run([str(deps/'esbuild/bin/esbuild'),str(HERE/'verify-view.js'),'--bundle','--log-level=error','--outfile='+str(temp/'bundle.js')],check=True,env={**os.environ,'NODE_PATH':str(deps)})
        (temp/'index.html').write_text('<meta charset="utf-8"><body><script src="bundle.js"></script></body>')
        browser=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--disable-dev-shm-usage','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-gpu-watchdog'])
        ctx=browser.new_context(offline=True)
        page=ctx.new_page();page.set_default_timeout(120000)
        errors=[];network=[]
        page.on('pageerror',lambda x: errors.append(str(x)))
        page.on('request',lambda r:network.append(r.url) if r.url.startswith(('http:','https:')) else None)
        page.goto((temp/'index.html').as_uri())
        for key,asset in IDS.items():
            page.evaluate("([id,b,slot])=>testLights.load(id,b,slot)", [key,inputs[asset],'TOP' if key=='hepa' else 'A2'])
        checks=page.evaluate("testLights.run()")
        shots=[('robot','idle','status','Flex · idle'),('robot','paused','status','Flex · paused'),('robot','running','status','Flex · running'),
               ('heater1','idle','status','Heater-Shaker · idle'),('heater1','heating','status','Heater-Shaker · heating'),('temperature','cooling','status','Temperature Module · cooling'),
               ('hepa','fanOn','uv','HEPA · fan on'),('hepa','uvOn','uv','HEPA · fan and UV on'),('hepa','blocked','uv','HEPA · open door'),
               ('hepa','uvOff','tube','UV tubes · off'),('hepa','uvOn','tube','UV tubes · visible component'),('hepa','blocked','tube','UV tubes · door interlock')]
        fig=Image.new('RGB',(1080,936),'white');draw=ImageDraw.Draw(fig)
        font=ImageFont.truetype('DejaVuSans.ttf',15)
        from io import BytesIO
        for i,(key,state,channel,label) in enumerate(shots):
            b64=page.evaluate("p=>testLights.capture(...p)",[key,state,channel])
            pic=Image.open(BytesIO(base64.b64decode(b64)))
            x,y=i%3*360,i//3*234;fig.paste(pic,(x,y));draw.text((x+12,y+209),label,font=font,fill='#252d30')
        fig.save(args.output/'hardware-lights.jpg',quality=92,subsampling=0)
        report={'browser':browser.version,'backend':'SwiftShader, WebGL 2','assetSource':'R09 + lights overlay' if args.overlay else 'R10 GLB','materials':counts,'checks':checks,'errors':errors,'network':network}
        assert not errors and not network,report
        (args.output/'lamps.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        browser.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path)
    parser.add_argument('dependencies',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--overlay',action='store_true')
    parser.add_argument('--chromium',default='/tmp/chromium')
    check(parser.parse_args())
