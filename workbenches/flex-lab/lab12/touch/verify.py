"""Exercise the prepared input modules with Chromium multi-touch and a real Three camera."""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent

APP = """import {Walk} from './navigation.js';
import * as T from 'three';
const eye = new T.PerspectiveCamera(55,1,.01,32);
let picks=0,uses=0,denied=0;
const canvas=document.getElementById('view');
const walk=new Walk(eye,canvas,{redraw(){},select(){picks++;},use(){uses++;},exit(){walk.leave();},rejected(){denied++;}});
walk.enter();walk.input.enter(false);
document.querySelector('#deckHudOpen').onclick=()=>walk.input.suspend();
document.querySelector('#closePanel').onclick=()=>walk.input.resume();
window.inputSample=()=>({state:walk.input.state,...walk.input.touchState(),picks,uses,denied,
    pos:eye.position.toArray(),view:eye.getWorldDirection(new T.Vector3()).toArray(),locked:document.pointerLockElement===canvas});
window.sampleSpeed=()=>{const p=eye.position.clone();walk.step(.01);const speed=eye.position.distanceTo(p)/.01;eye.position.copy(p);return speed;};
"""


def fixture(stage, folder):
    ui = stage / "ui"
    pad = (HERE/"pad.html").read_text().replace('id="pad" hidden','id="pad"')
    (folder/"app.js").write_text(APP)
    bundle = """const fs=require('fs'),path=require('path'),[ui,folder]=process.argv.slice(1);
require(path.resolve(ui,'../node_modules/esbuild')).buildSync({stdin:{contents:fs.readFileSync(path.join(folder,'app.js'),'utf8'),resolveDir:ui},bundle:true,minify:true,outfile:path.join(folder,'input.js')});"""
    subprocess.run(["node","-e",bundle,str(ui),str(folder)],check=True)
    (folder/"style.css").write_text((ui/"style.css").read_text())
    (folder/"index.html").write_text('''<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="stylesheet" href="style.css"><style>#stage{position:fixed;inset:0}#closePanel{position:absolute;top:65px;left:15px}</style>
</head><body class="immersive"><section id="stage"><canvas id="view" tabindex="0"></canvas>
<div id="walkHelp"></div><button id="deckHudOpen">配置</button><button id="closePanel">关闭</button>'''+pad+
'''</section><script src="input.js"></script></body></html>''')


class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def run(stage, output, executable):
    data = {"scope":"staged navigation, joystick and input modules with native Chromium touch and Three PerspectiveCamera","checks":[]}
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        fixture(stage, folder)
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=temp))
        Thread(target=server.serve_forever,daemon=True).start()
        url=f"http://127.0.0.1:{server.server_port}/index.html"
        try:
            with sync_playwright() as pw:
                b=pw.chromium.launch(executable_path=executable,args=["--no-sandbox","--disable-gpu","--disable-dev-shm-usage"])
                c=b.new_context(viewport={"width":780,"height":390},has_touch=True,is_mobile=True)
                p=c.new_page();p.goto(url);p.set_default_timeout(10000)
                data["chromium"]=b.version
                sample=lambda:p.evaluate("inputSample()")
                def check(name):
                    data["checks"].append(name)
                    output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
                    print(name,flush=True)
                assert sample()["state"]=="touch" and not sample()["locked"]
                dev=c.new_cdp_session(p)
                def native(kind, *points):
                    dev.send("Input.dispatchTouchEvent",{"type":kind,"touchPoints":[{"id":i,"x":x,"y":y} for i,x,y in points]})
                def shifted(a,dx,dy):return (a[0],a[1]+dx,a[2]+dy)
                def normal():
                    p.wait_for_function("inputSample().stickPointer===null && inputSample().lookPointer===null")
                box=p.locator("#pad").bounding_box()
                knob=p.locator("#stickThumb").bounding_box()
                radius=(box["width"]-knob["width"])/2-4
                left=(1,box["x"]+box["width"]/2,box["y"]+box["height"]/2)
                right=(2,540,160)
                native("touchStart",left)
                native("touchMove",shifted(left,2,-1))
                assert sample()["magnitude"]==0
                half=shifted(left,0,-(.14+.86*.5)*radius)
                native("touchMove",half)
                s=sample()
                v0=p.evaluate("sampleSpeed()")
                assert .42 < s["forward"] < .58 and abs(s["x"])<.03
                full=shifted(left,.85*radius,-.85*radius)
                native("touchMove",full)
                s=sample();v1=p.evaluate("sampleSpeed()")
                assert .64<s["x"]<.77 and .64<s["forward"]<.77 and .99<s["magnitude"]<=1
                assert .42 < v0/v1 < .58 and abs(v1-1.27)<.00001
                data["mPerSecond"]={"half":v0,"diagonalFull":v1}
                check("Radial dead zone stops drift; half throw produces half walking speed; a diagonal is capped at 1.27 m/s")

                native("touchStart",full,right)
                before=sample()
                native("touchMove",full,shifted(right,79,22))
                p.wait_for_function("v=>inputSample().view.some((x,i)=>Math.abs(v[i]-x)>.015)",arg=before["view"])
                p.wait_for_function("v=>inputSample().pos.some((x,i)=>Math.abs(v[i]-x)>.004)",arg=before["pos"])
                mid=sample()
                assert mid["stickPointer"] is not None and mid["lookPointer"] is not None and mid["stickPointer"]!=mid["lookPointer"]
                data["dualPointer"]={"stick":mid["stickPointer"],"look":mid["lookPointer"],"x":mid["x"],"forward":mid["forward"]}
                native("touchEnd");normal()
                stopped=sample()["pos"];p.wait_for_timeout(230)
                assert sample()["pos"]==stopped and p.evaluate("sampleSpeed()")==0
                assert sample()["picks"]==0
                check("Two native Chromium touch contacts simultaneously move and turn; releasing both immediately stops translation without selecting")
                native("touchStart",right);native("touchEnd")
                assert sample()["picks"]==1
                check("A stationary tap on the view still selects the aimed object")

                native("touchStart",left);native("touchMove",full);native("touchCancel");normal()
                native("touchStart",left);native("touchMove",full)
                p.locator("#deckHudOpen").evaluate("b=>b.click()")
                assert sample()["magnitude"]==0 and sample()["state"]=="suspended"
                native("touchEnd")
                # This lightweight harness calls the same panel handoff that the
                # workbench dialog uses. The integrated mobile suite exercises the dialog itself.
                p.locator("#closePanel").evaluate("b=>b.click()")
                p.wait_for_function("inputSample().state==='touch' && !inputSample().locked")
                check("Pointer cancellation and opening configuration clear the handle, close restores touch without mouse capture")
                p.set_viewport_size({"width":390,"height":780})
                assert p.locator("#pad").is_visible() and p.locator("#pad").bounding_box()["width"]>=90
                check("Landscape and portrait both retain a reachable thumb pad")
                c.close()

                # A fine primary pointer may coexist with touch hardware. Actual
                # touch input switches the unclaimed canvas to touch before its generated click.
                c=b.new_context(viewport={"width":780,"height":390},has_touch=True)
                c.add_init_script("""const native=window.matchMedia.bind(window);
                  window.matchMedia=q=>q==='(pointer: coarse)'?{matches:false}:q==='(any-pointer: fine)'?{matches:true}:native(q);""")
                p=c.new_page();p.goto(url)
                assert sample()["state"]=="waiting"
                p.locator("#view").tap(position={"x":525,"y":170})
                assert sample()["state"]=="touch" and not sample()["locked"]
                p.locator("#view").click(position={"x":520,"y":175})
                p.wait_for_function("inputSample().state==='locked' && inputSample().locked")
                check("On a hybrid pointer profile the first real touch activates touch, and a later genuine mouse click acquires native Pointer Lock")
                c.close();b.close()
        finally:
            server.shutdown();server.server_close()


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("stage",type=Path);a.add_argument("--output",type=Path,required=True);a.add_argument("--chromium",default=None)
    opts=a.parse_args();run(opts.stage.resolve(),opts.output,opts.chromium)
