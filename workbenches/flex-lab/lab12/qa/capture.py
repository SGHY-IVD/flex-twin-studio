"""Capture complete, already assembled R11/R12 production pages at repeatable world coordinates."""
import argparse
import base64
import hashlib
from io import BytesIO
import json
import os
import re
import tempfile
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from pathlib import Path

from PIL import Image, ImageStat
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent
VIEWS=json.loads((HERE/"views.json").read_text())
MATCH={"__CAMERA__":r"pos:([\w$]+)\.position\.toArray",
       "__RENDERER__":r"calls:([\w$]+)\?\.info\.render\.calls",
       "__ROOT__":r"roomClosed:([\w$]+)\?", "__PREVIEW__":r"preview:!!([\w$]+)",
       "__DOOR__":r"\bdoor:([\w$]+)\?\.open",
       "__BOUNDS__":r"let [\w$]+=([\w$]+)\([\w$]+\)\.getCenter\("}


def instrument(source, output, studio_only=False):
    html=source.read_text()
    start=html.rindex("window.flexReview={")
    contract=html[start:html.index("</script>",start)]
    hook=(HERE/"proof.js").read_text()
    for key,pat in MATCH.items():
        found=re.search(pat,contract)
        if not found:raise ValueError("Changed release contract: "+key)
        hook=hook.replace(key,found.group(1))
    if studio_only:
        # The studio and its built-in reference light are set up just before the room loads.
        # Use the release's real inspector, loader and controls but omit the unused room.
        segment=html.rfind('"#referenceLight"',0,start)
        head=html[max(0,segment-180000):segment]
        runtime=re.search(r'async function [\w$]+\(([\w$]+)=[\w$]+\)\{if\(!([\w$]+)\|\|!\1\)return;([\w$]+)\.leave\(\)',head)
        match=re.match(r'"#referenceLight"\),[\w$]+\)',html[segment:])
        if not runtime or not match:raise ValueError("Unrecognized native inspector bootstrap")
        _, ready, walk = runtime.groups()
        pos=segment+match.end()
        boundary=html[pos]
        if boundary not in ",;":raise ValueError("Expected room initialization boundary")
        bypass=f";if(true){{{ready}=true;{walk}={{leave(){{}}}};return}};"
        html=html[:pos]+bypass+html[pos+1:]
        start=html.rindex("window.flexReview={")
    output.write_text(html[:start]+hook+html[start:])



@contextmanager
def served_page(source, temporary):
    """Serve the on-demand production build and its original GLBs from loopback only."""
    if "_Stream" not in source.stem:
        yield temporary.as_uri(), None
        return

    class SourceHandler(SimpleHTTPRequestHandler):
        def translate_path(self, path):
            if path.partition("?")[0] == "/__qa.html":
                return str(temporary)
            return super().translate_path(path)
        def log_message(self, *_):
            pass

    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SourceHandler,directory=source.resolve().parent))
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    origin=f"http://127.0.0.1:{server.server_port}/"
    try:
        yield origin+"__qa.html", origin
    finally:
        server.shutdown()
        server.server_close()


def capture_metrics(image):
    gray=image.convert("L");hist=gray.histogram()
    return {"meanLuma":round(ImageStat.Stat(gray).mean[0],3),
            "percentiles":[int(next(i for i in range(256) if sum(hist[:i+1])>=(image.width*image.height)*p)) for p in [.05,.5,.95]],
            "whiteFraction":round(sum(hist[245:])/sum(hist),6)}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("html",type=Path);ap.add_argument("output",type=Path)
    ap.add_argument("--chromium",default=os.getenv("CHROMIUM"))
    ap.add_argument("--width",type=int,default=840);ap.add_argument("--height",type=int,default=525)
    ap.add_argument("--views",nargs="+",choices=list(VIEWS),default=list(VIEWS))
    ap.add_argument("--door-ms",type=float,required=True)
    ap.add_argument("--studio-only",action="store_true",help="Render the native single-object inspector, deferring room loading")
    ap.add_argument("--poster",action="store_true")
    ap.add_argument("--tile-poster",action="store_true",help="Render the cover in four exact frustum tiles with half-width buffers")
    args=ap.parse_args()
    if args.studio_only and (args.poster or any(not VIEWS[k].get("asset") for k in args.views)):
        ap.error("--studio-only requires only individual inspection views")
    args.output.mkdir(exist_ok=True,parents=True)
    report=args.output/"capture.json";source=hashlib.sha256(args.html.read_bytes()).hexdigest()
    result=json.loads(report.read_text()) if report.exists() else {"html":args.html.name,"sha256":source,"views":{}}
    if result["sha256"]!=source:raise ValueError("Output already contains a different release")
    errors=[];external=[]
    def save():
        result["consoleErrors"]=errors;result["externalRequests"]=external
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    def save_image(key, frame, spec):
        raw=base64.b64decode(frame.pop("image"))
        dest=args.output/(key+".png");dest.write_bytes(raw)
        with Image.open(dest) as image:
            metrics=capture_metrics(image)
            if key=="poster":image.convert("RGB").save(args.output/"scene.jpg",quality=94,optimize=True,subsampling=0)
        result["views"][key]={"sourceSHA256":source,"sourceFile":args.html.name,"camera":spec,"sha256":hashlib.sha256(raw).hexdigest(),**frame,**metrics}
        save();print(key,flush=True)
    with tempfile.TemporaryDirectory() as temp,sync_playwright() as pw,served_page(args.html,Path(temp)/"workbench.html") as (url, origin):
        file=Path(temp)/"workbench.html";instrument(args.html,file,args.studio_only)
        b=pw.chromium.launch(executable_path=args.chromium,args=["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage","--ignore-gpu-blocklist","--disable-gpu-watchdog","--disable-renderer-backgrounding"])
        ctx=b.new_context(offline=origin is None,viewport={"width":640,"height":380},device_scale_factor=1)
        page=ctx.new_page();page.set_default_timeout(360000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None)
        page.on("request",lambda q:external.append(q.url) if q.url.startswith(("http:","https:")) and not (origin and q.url.startswith(origin)) else None)
        page.goto(url,wait_until="domcontentloaded")
        print("Loading production HTML",flush=True)
        page.wait_for_function("window.flexReview&&(flexReview.state().ready||flexReview.state().failed)")
        state=page.evaluate("flexReview.state()")
        if not state["ready"]:raise ValueError("WebGL startup failed: "+str(errors))
        if not args.studio_only:page.wait_for_function("flexReview.state().calls>0")
        result["browser"]=b.version
        result["initial"]={"mode":state["mode"],"placed":state["placed"],"revision":state["revision"]}
        result["deferredRoom"]=args.studio_only
        if not args.studio_only:result["measurements"]=page.evaluate("r12Proof.nodes('^R12_.*(FOOT|PAD|PULL|HINGE)|FRONT_(UPPER|LOWER)_DOOR_HINGE_X$|STACKER.*(FOOT|FEET)|^SUPPORT_FOOT_|INSTRUMENT_WORKTOP__EXPORT|^FLEX_LAB_DEVICE$')")
        save();print("Default assembly ready",flush=True)
        if args.poster:
            pose={**VIEWS["overview"],"width":1280,"height":720}
            if args.tile_poster:
                merged=Image.new("RGB",(1280,720))
                for y in (0,360):
                    for x in (0,640):
                        tile=[x,y,640,360]
                        frame=page.evaluate("p=>r12Proof.frame(p)",{**pose,"tile":tile})
                        with Image.open(BytesIO(base64.b64decode(frame["image"]))) as image:
                            merged.paste(image,(x,y))
                        print(f"Poster tile {x},{y}",flush=True)
                stream=BytesIO();merged.save(stream,"PNG")
                frame.update(image=base64.b64encode(stream.getvalue()).decode(),size=[1280,720],tiles=[2,2])
            else:
                frame=page.evaluate("p=>r12Proof.frame(p)",pose)
            save_image("poster",frame,pose)
        # Stay in the release's complete room until all world-space photographs are recorded.
        for k in sorted(args.views,key=lambda name:bool(VIEWS[name].get("asset"))):
            spec=VIEWS[k];pose={**spec,"width":args.width,"height":args.height}
            if spec.get("asset"):
                active=page.evaluate("flexReview.state()")
                if active["selected"]!=spec["asset"] or not active["preview"]:
                    page.evaluate("""id=>{const inspecting=flexReview.state().mode==='inspect';document.querySelector('#assets [data-asset="'+id+'"]').click();if(!inspecting)document.querySelector('#inspect').click()}""",spec["asset"])
                    page.wait_for_function("id=>flexReview.state().preview&&flexReview.state().selected===id",arg=spec["asset"])
                page.evaluate("""on=>{const b=document.querySelector('#referenceLight');if((b.getAttribute('aria-pressed')==='true')!==on)b.click()}""",bool(spec.get("materialLight")))
            if k=="door":
                values=page.evaluate("([p,t])=>r12Proof.doorSeries(p,t)",[pose,args.door_ms])
                for value in values:save_image(f"door-{round(value['phase']*100):03d}",value,pose)
            else:save_image(k,page.evaluate("p=>r12Proof.frame(p)",pose),pose)
        b.close();save()
    if errors or external:raise ValueError("Unexpected console error or external request")


if __name__=="__main__":
    main()
