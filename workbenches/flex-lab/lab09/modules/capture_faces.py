"""Capture released GLBs using the R09 renderer at reproducible reference-facing angles."""
import argparse
import base64
import hashlib
import importlib.util
import json
import os
import re
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
qa = HERE.parent / "visualqa/capture.py"
spec = importlib.util.spec_from_file_location("capture_visualqa", qa)
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)
SHOTS = {
    "heater_rear": ("R03/modules/flex_heater_shaker_module_v1_left", [-1.05,.69,1.42]),
    "deep": ("R04/shaker/opentrons_96_deep_well_adapter", [-1.1,.91,1.45]),
    "hepa_top": ("R03/hepa/flex_hepa_uv_module", [.94,.58,1.28]),
    "reader": ("R03/modules/opentrons_flex_lid_absorbance_plate_reader_module", [-1.15,.72,1.32]),
    "stacker": ("R03/stacker/flex_stacker_gen1", [1,.21,1.56]),
    "vac_exploded": ("R03/vacuum/common/vacuum_control_box", [-.84,.65,1.3]),
}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("html", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--poses", type=Path, help="Reuse an earlier capture's exact coordinates")
    args = cli.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    fixed = json.loads(args.poses.read_text())["views"] if args.poses else {}
    info = {"htmlSha256":hashlib.sha256(args.html.read_bytes()).hexdigest(), "views":{}, "errors":[]}
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        leaf = Path(tmp)/"capture.html"
        capture.instrument(args.html,leaf)
        html=leaf.read_text()
        preview=re.search(r"bounds\(\) \{\s*const box = ([\w$]+)\(([\w$]+)\);",html[html.rindex("window.flexCameraAudit ="):])
        if not preview:
            raise ValueError("Missing production review object")
        name=preview[2]
        mark="window.flexCameraAudit = {"
        # Same Heater-Shaker hardware in the official product photo, before insertion
        # into the optional Flex caddy. The packaged model and pose are unmodified.
        helper="window.hideReviewCaddy=()=>{"+name+".traverse(o=>{if(o.isMesh&&o.name.startsWith('CADDY_'))o.visible=false;});};"
        html=html.replace(mark,helper+mark,1)
        leaf.write_text(html)
        exe=os.environ.get("CHROMIUM") or ("/tmp/chromium" if Path("/tmp/chromium").is_file() else pw.chromium.executable_path)
        browser=pw.chromium.launch(executable_path=exe,args=capture.BROWSER_ARGS)
        ctx=browser.new_context(offline=True,viewport={"width":720,"height":500},device_scale_factor=1)
        page=ctx.new_page()
        page.set_default_timeout(195000)
        page.on("pageerror",lambda e:info["errors"].append(str(e)))
        page.on("console",lambda e:info["errors"].append(e.text) if e.type=="error" else None)
        page.goto(leaf.as_uri(),wait_until="domcontentloaded")
        page.wait_for_function("window.flexReview && flexReview.state().ready")
        page.add_style_tag(content="#stage{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important}#stage>*:not(canvas){display:none!important}")
        page.wait_for_function('document.querySelector("#view").width===720')
        for key,(asset,offset) in SHOTS.items():
            page.evaluate("""id=>{
                const inspecting=flexReview.state().mode==='inspect';
                document.querySelector('#assets [data-asset="'+id+'"]').click();
                if (!inspecting) document.querySelector('#inspect').click();
            }""",asset)
            page.wait_for_function("id=>flexReview.state().preview&&flexReview.state().selected===id",arg=asset)
            if key=="heater_rear":
                page.evaluate("hideReviewCaddy()")
            bounds=page.evaluate("flexCameraAudit.bounds()")
            pose=fixed[key]["pose"] if fixed else capture.studio_pose(bounds,{"offset":offset,"fill":.89},720/500)
            frame=page.evaluate("pose=>flexCameraAudit.frame(pose)",pose)
            buf=base64.b64decode(frame.pop("image").split(",",1)[1])
            (args.output/(key+".png")).write_bytes(buf)
            info["views"][key]={"asset":asset,"pose":pose,"sha256":hashlib.sha256(buf).hexdigest(),**frame}
            print(key,flush=True)
        browser.close()
    (args.output/"poses.json").write_text(json.dumps(info,indent=2)+"\n")
    if info["errors"]:
        raise ValueError(info["errors"])


if __name__=="__main__":
    main()
