"""Compare labware present/absent through installed and hidden panes in a release page."""
import argparse
import base64
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

from io import BytesIO

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from capture import MATCH, VIEWS, instrument, served_page

CAMERAS = {
    "front": {"eye":[.498,1.40,-.32], "target":[.498,1.12,-1.215], "fov":33},
    "left": {"eye":[-.54,1.405,-1.295], "target":[.45,1.13,-1.295], "fov":32},
    "oblique": {"eye":[-.34,1.47,-.39], "target":[.49,1.12,-1.23], "fov":28},
}
ORIGIN = [.3078,1.053,-1.0298]
FLAT, DEEP = "R04/core/nest_96_wellplate_200ul_flat", "R04/core/nest_96_wellplate_2ml_deep"
HOLDER, RACK, TIP = "R04/tips/opentrons_flex_96_tiprack_adapter", "R04/tips/flex_empty_tiprack_1000ul", "R04/tips/flex_tip_1000ul"


def prepare(source, copy, single):
    instrument(source,copy,single)
    html=copy.read_text()
    start=html.rindex("window.flexReview={")
    contract=html[start:html.index("</script>",start)]
    code=(HERE/"probe.js").read_text()
    for token,pattern in {**MATCH,"__ASSEMBLY__":r"assembly:([\w$]+)\?\.diagnostics"}.items():
        if token in code:
            match=re.search(pattern,contract)
            if not match: raise ValueError("Release symbol missing "+token)
            code=code.replace(token,match.group(1))
    copy.write_text(html[:start]+code+html[start:])


def mount(page, asset, target):
    before={v['id'] for v in page.evaluate("flexReview.state().placed")}
    page.evaluate("""([asset,target])=>{
      document.querySelector('#assets [data-asset="'+asset+'"]').click();
      const dest=document.querySelector('#mountTo');
      if(![...dest.options].some(o=>o.value===target))throw Error('No target '+target+' for '+asset);
      dest.value=target;document.querySelector('#mount').click();
    }""",[asset,target])
    page.wait_for_function("ids=>flexReview.state().placed.some(e=>!ids.includes(e.id))",arg=list(before))
    return next(v["id"] for v in page.evaluate("flexReview.state().placed") if v["id"] not in before)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("release",type=Path);cli.add_argument("output",type=Path)
    cli.add_argument("--chromium",default="/tmp/chromium")
    cli.add_argument("--stage",choices=["default","mounted","inspect"],required=True)
    cli.add_argument("--views",nargs="+",default=list(CAMERAS),choices=CAMERAS)
    cli.add_argument("--width",default=560,type=int)
    cli.add_argument("--poster",type=Path,help="Output default assembly before any additions at the R12 fixed hero camera")
    cli.add_argument("--per-asset",action="store_true",help="Also isolate each selected labware asset separately")
    args=cli.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    write=args.output/"visibility.json"
    report={"workbench":args.release.name,"sha256":hashlib.sha256(args.release.read_bytes()).hexdigest(),"stage":args.stage,"camera":{},"errors":[]}
    save=lambda:write.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    with tempfile.TemporaryDirectory() as t,sync_playwright() as pw:
        copied=Path(t)/"qa.html";prepare(args.release,copied,args.stage=="inspect")
        with served_page(args.release,copied) as (url,origin):
            browser=pw.chromium.launch(executable_path=args.chromium,args=["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage","--disable-gpu-watchdog","--ignore-gpu-blocklist"])
            ctx=browser.new_context(viewport={"width":460,"height":288},device_scale_factor=1,offline=origin is None)
            page=ctx.new_page();page.set_default_timeout(180000)
            page.on("pageerror",lambda err:report["errors"].append(str(err)))
            print("Loading "+args.stage+" workbench",flush=True)
            page.goto(url,wait_until="domcontentloaded")
            page.wait_for_function("window.flexReview && flexReview.state().ready")
            print("Native workbench initialized",flush=True)
            report["browser"]=browser.version
            report["default"]=page.evaluate("flexReview.state().placed")
            if args.poster:
                if args.stage=="inspect":raise ValueError("The cover requires the installed room")
                pose={**VIEWS["overview"],"width":1280,"height":720}
                canvas=Image.new("RGB",(1280,720))
                for y in (0,360):
                    for x in (0,640):
                        tile=page.evaluate("p=>r12Proof.frame(p)",{**pose,"tile":[x,y,640,360]})
                        with Image.open(BytesIO(base64.b64decode(tile["image"]))) as piece:
                            canvas.paste(piece,(x,y))
                        print(f"Poster tile {x},{y}",flush=True)
                args.poster.parent.mkdir(parents=True,exist_ok=True)
                canvas.save(args.poster,quality=94,subsampling=0,optimize=True)
                report["poster"]={"sha256":hashlib.sha256(args.poster.read_bytes()).hexdigest(),"camera":pose}
                save();print("poster",flush=True)
            ids=["existing-deep96","existing-flat96","existing-tips"]
            if args.stage=="mounted":
                adapter=next(x['id'] for x in report["default"] if x["assetId"]=="R04/shaker/opentrons_96_deep_well_adapter")
                plate=mount(page,DEEP,"@"+adapter)
                holder=mount(page,HOLDER,"B2")
                rack=mount(page,RACK,"@"+holder)
                tip=mount(page,TIP,"@"+rack+":H1")
                ids += [plate,tip]
                report["addedTargets"]={"B1Deep":plate,"B2Tip":tip}
            if args.stage=="inspect":
                page.evaluate("""()=>{document.querySelector('#assets [data-asset="R05/device/flex"]').click();document.querySelector('#inspect').click()}""")
                page.wait_for_function("flexReview.state().preview")
            report["loaded"]=page.evaluate("flexReview.state().placed")
            for name in args.views:
                pose={**CAMERAS[name],"width":args.width,"height":round(args.width*5/8)}
                if args.stage=="inspect":
                    for field in ["eye","target"]:pose[field]=[n-offset for n,offset in zip(pose[field],ORIGIN)]
                meta=page.evaluate("p=>windowReview.metadata(p)",pose)
                if not meta["paneDrawables"] or any(k not in {r["id"] for r in meta["instances"]} for k in ids):
                    raise RuntimeError("Missing target nodes or window glazing")
                rec=report["camera"][name]={"pose":pose,**meta,"frames":{}};save()
                groups={"all":[], "absent":ids}
                if args.per_asset:groups.update({i:[i] for i in ids})
                for pane in ["closed","hidden"]:
                    for label,omit in groups.items():
                        frame=page.evaluate("p=>windowReview.capture(p)",{"pose":pose,"hidePanes":pane=="hidden","hideIds":omit})
                        payload=base64.b64decode(frame.pop("image"));key=f"{name}-{pane}-{label}"
                        dest=args.output/(key+".png");dest.write_bytes(payload)
                        rec["frames"][key]={"sha256":hashlib.sha256(payload).hexdigest(),"hiddenIds":omit,**frame}
                        save();print(key,flush=True)
            browser.close()
    if report["errors"]:raise ValueError(report["errors"])


if __name__=="__main__":
    main()
